"""One batch, four records: stock value, journals, project cost and the project's analytic account.

Making a unit moves cost between stock accounts. Nothing reaches the project until the unit is delivered
or its scrap is charged, and it then reaches every record once. The comparison reads each record from its
own source, so a difference is visible instead of being derived away.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL
from odoo.addons.jakh_operations.models.material_workflow import _MATERIAL_POST
from odoo.addons.jakh_operations.models.procurement import FINANCIAL
from odoo.addons.jakh_operations.models.report_datasets import flush_fields
from .access import _LINK, authorise
from .loss import losses

MONEY = 'jakh_core.group_finance,jakh_core.group_auditor'
KINDS = [('material', 'Components used'), ('labour', 'Labour and overhead'), ('finished', 'Finished units'),
         ('parts', 'Sub-assemblies and offcuts'), ('wip', 'Left in work in progress'), ('site', 'Delivered to site'),
         ('scrap_project', 'Scrap charged to the project'), ('scrap_company', 'Scrap charged to the company'),
         ('loss_project', 'Repair and reversal losses charged to the project'),
         ('loss_company', 'Repair and reversal losses charged to the company'), ('loss_open', 'Losses waiting for Finance')]
STATUSES = [('matched', 'Matched'), ('correct', 'To correct'), ('charge', 'Waiting for Finance'), ('review', 'Check the setup')]
_REVALUE = object()  # Set by Odoo's own valuation replay. An RPC context cannot supply it.
_STOCKED = object()  # Work whose cost stays in stock until delivery.


def movements():
    """Every posted movement of every batch, with its value in stock and in the journals.

    ``side`` gives the sign within its own kind. ``flow`` is -1 into an order and 1 out of it.
    A unit that a repair took in and gave back counts once.
    """
    return SQL("""
        SELECT src.release_id, src.kind, src.side, src.flow, src.move_id, m.product_id, project.account_id,
               CASE WHEN m.is_out THEN -m.value ELSE m.value END AS stock,
               COALESCE(posted.amount, 0) + COALESCE(fixed.amount, 0) AS journal,
               (posted.amount IS NULL AND m.value != 0)::int AS missing,
               COALESCE(fact.amount, 0) AS project, COALESCE(analytic.amount, 0) AS analytic
          FROM (
            SELECT batch.id AS release_id, raw.id AS move_id, -1 AS flow,
                   CASE WHEN COALESCE(made.fabrication_rework_id, made.fabrication_relabel_id) IS NOT NULL AND raw.product_id = made.product_id THEN 3
                        WHEN part.id IS NOT NULL THEN 4 ELSE 1 END AS kind,
                   CASE WHEN COALESCE(made.fabrication_rework_id, made.fabrication_relabel_id) IS NOT NULL AND raw.product_id = made.product_id
                             OR part.id IS NOT NULL THEN -1 ELSE 1 END AS side
              FROM jakh_fabrication_release batch
              JOIN mrp_production root ON root.id = batch.production_id
              JOIN mrp_production made ON made.production_group_id = root.production_group_id
              JOIN stock_move raw ON raw.raw_material_production_id = made.id AND raw.state = 'done' AND raw.is_scrap IS NOT TRUE
              LEFT JOIN LATERAL (
                SELECT sub.id FROM mrp_production sub
                 WHERE sub.production_group_id = root.production_group_id AND sub.fabrication_part_id IS NOT NULL
                   AND sub.product_id = raw.product_id LIMIT 1) part ON TRUE
            UNION ALL
            SELECT batch.id, output.id, 1, CASE WHEN output.product_id = root.product_id THEN 3 ELSE 4 END, 1
              FROM jakh_fabrication_release batch
              JOIN mrp_production root ON root.id = batch.production_id
              JOIN mrp_production made ON made.production_group_id = root.production_group_id
              JOIN stock_move output ON output.production_id = made.id AND output.state = 'done' AND output.is_scrap IS NOT TRUE
            UNION ALL
            SELECT batch.id, m.id, CASE WHEN back.production_id IS NULL THEN 1 ELSE -1 END,
                   CASE WHEN m.product_id = root.product_id THEN 3 WHEN back.production_id IS NULL AND part.id IS NULL THEN 1 ELSE 4 END,
                   CASE WHEN back.production_id IS NULL AND part.id IS NOT NULL THEN 1 ELSE -1 END
              FROM jakh_fabrication_release batch
              JOIN mrp_production root ON root.id = batch.production_id
              JOIN mrp_production made ON made.production_group_id = root.production_group_id
              JOIN mrp_unbuild undone ON undone.mo_id = made.id
              JOIN stock_move m ON m.unbuild_id = undone.id AND m.state = 'done'
              JOIN stock_move back ON back.id = m.origin_returned_move_id
              LEFT JOIN LATERAL (
                SELECT sub.id FROM mrp_production sub
                 WHERE sub.production_group_id = root.production_group_id AND sub.fabrication_part_id IS NOT NULL
                   AND sub.product_id = m.product_id LIMIT 1) part ON TRUE
            UNION ALL
            SELECT link.jakh_fabrication_release_id, site.id, 0, 6,
                   CASE WHEN site.jakh_material_return_id IS NULL THEN 1 ELSE -1 END
              FROM jakh_fabrication_release_jakh_material_request_rel link
              JOIN stock_move site ON site.jakh_material_request_id = link.jakh_material_request_id AND site.state = 'done'
            UNION ALL
            SELECT scrap.release_id, scrap.move_id, 0, CASE WHEN scrap.charge = 'project' THEN 7 ELSE 8 END, 1
              FROM jakh_fabrication_scrap scrap WHERE scrap.state = 'posted' AND scrap.move_id IS NOT NULL
          ) src
          JOIN stock_move m ON m.id = src.move_id
          JOIN jakh_fabrication_release batch ON batch.id = src.release_id
          JOIN jakh_fabrication_demand demand ON demand.id = batch.demand_id
          JOIN project_project project ON project.id = demand.project_id
          LEFT JOIN LATERAL (
            SELECT SUM(line.debit) AS amount FROM account_move_line line
             WHERE line.stock_move_id = m.id AND line.move_id = m.account_move_id AND line.parent_state = 'posted') posted ON TRUE
          LEFT JOIN LATERAL (
            SELECT SUM(line.balance) AS amount FROM jakh_fabrication_adjustment_line change
              JOIN account_move_line line ON line.id = change.line_id AND line.parent_state = 'posted'
             WHERE change.move_id = m.id AND change.loss_id IS NULL) fixed ON TRUE
          LEFT JOIN LATERAL (
            SELECT SUM(entry.amount) AS amount FROM jakh_project_control_entry entry
             WHERE src.kind IN (6, 7) AND entry.source_id = m.id AND entry.source_model = 'stock.move'
               AND entry.entry_type = 'actual_cost') fact ON TRUE
          LEFT JOIN LATERAL (
            SELECT -SUM(charge.amount) AS amount FROM account_move_line line
              JOIN account_analytic_line charge ON charge.move_line_id = line.id AND charge.account_id = project.account_id
             WHERE src.kind IN (6, 7) AND line.stock_move_id = m.id) analytic ON TRUE
    """)


class Cost(models.Model):
    _name = 'jakh.fabrication.cost'
    _description = 'Fabrication cost check'
    _auto = False
    _order = 'release_id desc, id'
    _depends = {
        'jakh.fabrication.release': ['demand_id', 'production_id', 'issues', 'company_id'],
        'jakh.fabrication.demand': ['project_id'],
        'jakh.fabrication.scrap': ['release_id', 'move_id', 'state', 'charge'],
        'jakh.fabrication.adjustment.line': ['move_id', 'line_id', 'loss_id'],
        'jakh.fabrication.loss': ['release_id', 'production_id', 'unbuild_id', 'move_id', 'charge', 'state', 'journal_id', 'account_id'],
        'mrp.unbuild': ['mo_id'],
        'project.project': ['account_id'],
        'mrp.production': ['production_group_id', 'product_id', 'fabrication_rework_id', 'fabrication_part_id', 'fabrication_relabel_id'],
        'mrp.workorder': ['production_id'],
        'mrp.workcenter.productivity': ['workorder_id', 'account_move_line_id'],
        'stock.move': ['value', 'state', 'is_out', 'is_scrap', 'product_id', 'raw_material_production_id', 'production_id',
                       'unbuild_id', 'origin_returned_move_id', 'account_move_id', 'jakh_material_request_id', 'jakh_material_return_id'],
        'account.move.line': ['stock_move_id', 'move_id', 'debit', 'balance', 'parent_state'],
        'account.analytic.line': ['move_line_id', 'account_id', 'amount'],
        'jakh.project.control.entry': ['source_model', 'source_id', 'entry_type', 'amount'],
    }

    release_id = fields.Many2one('jakh.fabrication.release', readonly=True, string='Fabrication release')
    company_id = fields.Many2one('res.company', readonly=True)
    project_id = fields.Many2one('project.project', readonly=True, string='Project')
    currency_id = fields.Many2one(related='company_id.currency_id')
    kind = fields.Selection(KINDS, readonly=True, string='Cost')
    stock_value = fields.Monetary(readonly=True, string='Stock value', help='What the posted stock movements are worth now.')
    journal_value = fields.Monetary(readonly=True, string='In the journals', help='What was posted in the accounts, with corrections.')
    project_value = fields.Monetary(readonly=True, string='Project cost', help='Actual cost in project control.')
    analytic_value = fields.Monetary(readonly=True, string='Project account', help='Cost on the project\'s analytic account.')
    difference = fields.Monetary(readonly=True, string='Difference', help='Stock value less journals.')
    status = fields.Selection(STATUSES, readonly=True, string='Check')

    @property
    def _table_sql(self):
        # Movement values are stored to the cent. Labour is rounded once per work centre account, so
        # a cent for each posting can stay in work in progress. Differences of one product that cancel out, as
        # after a reversal, need no correction. Those of two products do: their accounts can differ.
        return SQL("""(
            SELECT fact.release_id::bigint * 100 + fact.kind AS id, fact.release_id, batch.company_id, demand.project_id,
                   (ARRAY['material','labour','finished','parts','wip','site','scrap_project','scrap_company',
                           'loss_project','loss_company','loss_open'])[fact.kind] AS kind,
                   SUM(fact.stock) AS stock_value, SUM(fact.journal) AS journal_value,
                   SUM(fact.project) AS project_value, SUM(fact.analytic) AS analytic_value,
                   SUM(fact.stock) - SUM(fact.journal) AS difference,
                   CASE WHEN SUM(fact.missing) > 0 THEN 'review'
                        WHEN fact.kind IN (2, 5) THEN
                             CASE WHEN ABS(SUM(fact.stock) - SUM(fact.journal)) <= 0.01 * SUM(fact.postings) THEN 'matched' ELSE 'review' END
                        WHEN fact.kind = 11 THEN 'charge'
                        WHEN BOOL_OR(ABS(fact.stock - fact.journal) >= 0.005) THEN 'correct'
                        WHEN fact.kind IN (6, 7, 9) AND (ABS(SUM(fact.project) - SUM(fact.journal)) >= 0.005
                             OR BOOL_OR(fact.account_id IS NOT NULL) AND ABS(SUM(fact.analytic) - SUM(fact.project)) >= 0.005) THEN 'review'
                        ELSE 'matched' END AS status
              FROM (
               SELECT found.release_id, found.kind, found.source, found.account_id, SUM(found.stock) AS stock, SUM(found.journal) AS journal,
                      SUM(found.missing) AS missing, SUM(found.project) AS project, SUM(found.analytic) AS analytic, COUNT(*) AS postings
                 FROM (
                SELECT entry.release_id, part.kind, entry.product_id AS source, part.stock, part.journal, part.missing, part.project,
                       part.analytic, entry.account_id
                  FROM (%(movements)s) entry
                 CROSS JOIN LATERAL (VALUES
                    (entry.kind, entry.side * entry.stock, entry.side * entry.journal, entry.missing, entry.project, entry.analytic),
                    (2, entry.flow * entry.stock, 0, 0, 0, 0),
                    (5, 0, -entry.flow * entry.journal, 0, 0, 0)
                 ) AS part(kind, stock, journal, missing, project, analytic)
                 WHERE entry.flow != 0 OR part.kind = entry.kind
                UNION ALL
                SELECT batch.id, part.kind, 0, 0, labour.amount, 0, 0, 0, NULL
                  FROM jakh_fabrication_release batch
                  JOIN mrp_production root ON root.id = batch.production_id
                  JOIN mrp_production made ON made.production_group_id = root.production_group_id
                  JOIN LATERAL (
                    SELECT SUM(line.debit) AS amount FROM account_move_line line
                     WHERE line.parent_state = 'posted' AND line.move_id IN (
                        SELECT cost.move_id FROM mrp_workorder work
                          JOIN mrp_workcenter_productivity spent ON spent.workorder_id = work.id
                          JOIN account_move_line cost ON cost.id = spent.account_move_line_id
                         WHERE work.production_id = made.id)) labour ON labour.amount IS NOT NULL
                 CROSS JOIN (VALUES (2), (5)) AS part(kind)
                UNION ALL
                SELECT loss.release_id, part.kind, -loss.id, part.stock, part.journal, 0, part.project, part.analytic, loss.account_id
                  FROM (%(losses)s) loss
                 CROSS JOIN LATERAL (VALUES
                    (CASE WHEN loss.state = 'open' THEN 11 WHEN loss.charge = 'project' THEN 9 ELSE 10 END,
                     loss.stock, loss.journal, loss.project, loss.analytic),
                    (2, loss.stock, 0, 0, 0),
                    (5, loss.ledger - loss.journal, -loss.journal, 0, 0)
                 ) AS part(kind, stock, journal, project, analytic)
                 ) found
                GROUP BY found.release_id, found.kind, found.source, found.account_id
              ) fact
              JOIN jakh_fabrication_release batch ON batch.id = fact.release_id
              JOIN jakh_fabrication_demand demand ON demand.id = batch.demand_id
             GROUP BY fact.release_id, fact.kind, batch.company_id, demand.project_id
        )""", movements=movements(), losses=losses(), to_flush=flush_fields(self))

    def action_journals(self):
        """The journal items behind this line."""
        self.ensure_one()
        self.check_access('read')
        batch = authorise(self.release_id, ['group_finance', 'group_auditor'], 'read')
        lines = batch.env['account.move.line']
        if self.kind in ('labour', 'wip'):
            lines |= batch.orders.workorder_ids.time_ids.account_move_line_id.move_id.line_ids
        if self.kind == 'wip' or self.kind.startswith('loss'):
            chosen = batch.losses.filtered(lambda loss: self.kind == 'wip' or self.kind == (
                'loss_open' if loss.state == 'open' else 'loss_' + loss.charge))
            lines |= chosen.journal_id.line_ids | batch.adjustment_ids.line_ids.filtered(lambda line: line.loss_id in chosen).line_id
            if self.kind == 'loss_open':
                for order in chosen.production_id:
                    lines |= order.workorder_ids.time_ids.account_move_line_id.move_id.line_ids
                    lines |= lines.search([('parent_state', '=', 'posted'), ('stock_move_id', 'in', order.move_raw_ids.ids)])
        if self.kind != 'labour' and not self.kind.startswith('loss'):
            number = [kind for kind, _label in KINDS].index(self.kind) + 1
            chosen = SQL('flow != 0') if self.kind == 'wip' else SQL('kind = %s', number)
            self.env.cr.execute(SQL('SELECT move_id FROM (%s) entry WHERE release_id = %s AND %s', movements(), batch.id, chosen))
            lines |= lines.search([('parent_state', '=', 'posted'), ('stock_move_id', 'in', [row[0] for row in self.env.cr.fetchall()])])
        return dict(type='ir.actions.act_window', res_model='account.move.line', name=_('Journal Items'),
                    view_mode='list,form', domain=[('id', 'in', lines.ids)])


class CostedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    cost_ids = fields.One2many('jakh.fabrication.cost', 'release_id', readonly=True, groups=MONEY, string='Cost check')
    cost_status = fields.Selection(STATUSES, compute='_cost_check', compute_sudo=True, groups=MONEY, string='Cost records')
    cost_difference = fields.Monetary(compute='_cost_check', compute_sudo=True, groups=MONEY, string='Not yet in the journals')
    waiting_value = fields.Monetary(compute='_cost_ahead', compute_sudo=True, groups=MONEY, string='Made, not yet on site')
    remaining_value = fields.Monetary(compute='_cost_ahead', compute_sudo=True, groups=MONEY, string='Still to make, at current cost')

    @api.depends('cost_ids.status', 'cost_ids.difference')
    def _cost_check(self):
        for row in self:
            found = set(row.cost_ids.mapped('status'))
            row.cost_status = next((status for status in ('correct', 'charge', 'review') if status in found), 'matched' if found else False)
            row.cost_difference = max((abs(line.difference) for line in row.cost_ids if line.status in ('correct', 'review')), default=0)

    @api.depends('cost_ids.stock_value', 'scraps.state', 'received_units', 'given_units', 'production_id.production_group_id.production_ids.state')
    def _cost_ahead(self):
        """What the project will still be charged for this batch. Purchases for it may already be committed."""
        for row in self:
            value = {line.kind: line.stock_value for line in row.cost_ids}
            lost = row.scraps.filtered(lambda item: item.state == 'posted' and item.kind in ('reject', 'finished')).move_id
            shared = (row.received_units - row.given_units) * row.bom_id.product_id.with_company(row.company_id).standard_price
            row.waiting_value = max(0, value.get('finished', 0) - value.get('site', 0) + sum(lost.mapped('value')) + shared)
            active = row.orders.filtered(lambda order: order.state not in ('done', 'cancel'))
            parts = row.parts.bom_id.product_id
            needed = active.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel') and move.product_id not in parts)
            units = active.filtered('fabrication_rework_id').product_id
            materials = sum(
                move.uom_id._compute_quantity(move.product_uom_qty, move.product_id.uom_id)
                * move.product_id.with_company(row.company_id).standard_price
                for move in needed if move.product_id not in units)
            work = sum(max(work.duration_expected, work.duration) / 60 * work.workcenter_id.costs_hour
                       for work in active.workorder_ids if work.state != 'cancel')
            # Sub-assemblies already made are used by the units still open.
            row.remaining_value = value.get('parts', 0) + materials + work if active else 0


class ValuedProduct(models.Model):
    _inherit = 'product.product'

    def _correct_inventory_valuation(self, from_date):
        return super(ValuedProduct, self.with_context(_fabrication_value=_REVALUE))._correct_inventory_valuation(from_date)


class CostedMove(models.Model):
    _inherit = 'stock.move'

    _fabrication_site_idx = models.Index('(jakh_material_request_id) WHERE jakh_material_request_id IS NOT NULL')

    def _fabrication_site(self):
        """Site movements of fabricated units. A lookup only: it ignores project visibility and returns no data."""
        requests = self.sudo().jakh_material_request_id
        if not requests:
            return self.browse()
        releases = self.env['jakh.fabrication.release']
        releases.flush_model(['issues'])
        self.env.cr.execute("""SELECT jakh_material_request_id FROM jakh_fabrication_release_jakh_material_request_rel
                                WHERE jakh_material_request_id = ANY(%s)""", [requests.ids])
        found = {row[0] for row in self.env.cr.fetchall()}
        return self.filtered(lambda move: move.sudo().jakh_material_request_id.id in found)

    def write(self, vals):
        """A supplier's bill can change what a delivered unit cost. The ERP refuses that for loose material,
        which would block the bill here. Take the new stock value and leave the posted journal and the
        project's cost alone. The cost check then shows the difference for Finance to post."""
        if set(vals) == {'value'} and self.env.context.get('_fabrication_value') is _REVALUE:
            units = self._fabrication_site()
            if units:
                if self - units:
                    (self - units).write(vals)
                return super(CostedMove, units.with_context(_jakh_material_posting=_MATERIAL_POST)).write(vals)
        return super().write(vals)

    def _jakh_price_follows(self):
        """A batch shows a new price in its own cost check, where Finance reviews and posts it."""
        scrapped = self.env['jakh.fabrication.scrap'].sudo().search([('move_id', 'in', self.ids)]).move_id
        batch = self.filtered(lambda move: move._fabrication_orders()._controlled())
        return super()._jakh_price_follows() - self._fabrication_site() - batch - scrapped

    def _set_value(self, recompute_date=None, skip_check=False):
        changed = super()._set_value(recompute_date=recompute_date, skip_check=skip_check)
        if changed and not skip_check:
            # Odoo revalues what left stock, but not what came back from it: units from site, and components
            # of an order that was reversed.
            taken = changed.filtered(lambda move: move.sudo().raw_material_production_id.fabrication_reversal_id)
            back = (changed._fabrication_site() | taken).returned_move_ids.filtered(lambda move: move.state == 'done')
            if back:
                back.with_context(_fabrication_value=_REVALUE)._set_value(recompute_date=min(back.mapped('date')))
        return changed

    def _get_account_move_line_vals(self):
        """Tie each journal item to its movement, and charge the project where the cost reaches it."""
        values = super()._get_account_move_line_vals()
        if self._fabrication_site():
            request = self.sudo().jakh_material_request_id
            self._charge_project(values, request.project_id, request.consumption_location_id.valuation_account_id)
        elif self._fabrication_orders()._controlled():
            for line in values:
                line['stock_move_id'] = self.id
        return values

    def _charge_project(self, values, project, account):
        if project.account_id:
            for line in values:
                if line['account_id'] == account.id:
                    line['analytic_distribution'] = {str(project.account_id.id): 100}

    def _create_analytic_move(self):
        """Components enter a stocked unit. Its delivery charges the project, through the journal."""
        stocked = self.filtered(lambda move: move.raw_material_production_id.sudo()._stocked())
        return super(CostedMove, self - stocked - self._fabrication_site())._create_analytic_move()


class PurchaseLine(models.Model):
    _inherit = 'purchase.order.line'

    def _prepare_account_move_line(self, move=False):
        """The ERP names the project on every requisition bill. A batch's components are stock, and the project is
        charged when the finished units are delivered. Naming it here as well would charge the project twice."""
        values = super()._prepare_account_move_line(move=move)
        request = self.jakh_request_line_id.request_id
        if request and self.product_id.is_storable and self.product_id.valuation == 'real_time' and request._for_fabrication():
            values['analytic_distribution'] = False
        return values


class PurchaseRequest(models.Model):
    _inherit = 'jakh.purchase.request'

    def _for_fabrication(self):
        return any(self.env['jakh.fabrication.' + name].sudo().search_count([(field, 'in', self.ids)], limit=1) for name, field in (
            ('release', 'shortage_id'), ('release', 'earlier_requests'), ('revision', 'shortage_id'), ('part', 'shortage_id'),
            ('replacement', 'shortage_id'), ('rework', 'shortage_id'), ('scrap', 'shortage_id')))


class LandedCost(models.Model):
    _inherit = 'stock.landed.cost'

    def button_validate(self):
        """Odoo leaves the share of goods already used in the freight account and still raises their stock value.
        Correcting a batch for that would count the freight twice. The ERP's own landed cost charges the project."""
        for move in self.sudo().valuation_adjustment_lines.move_id or self.sudo()._get_targeted_move_ids():
            if move.production_id._controlled():
                raise UserError(_('The cost of a fabricated unit comes from its own production order. Do not add a landed cost to it.'))
            if move.uom_id.compare(move.remaining_qty, move._get_valued_qty()) < 0:
                used = self.env['stock.move'].sudo().search([
                    ('product_id', '=', move.product_id.id), ('raw_material_production_id', '!=', False), ('state', '=', 'done'),
                    ('company_id', '=', move.company_id.id), ('date', '>=', move.date)]).raw_material_production_id
                if used._controlled():
                    raise UserError(_('Some of %s is already built into fabricated units. Use Landed costs in Procurement, which '
                                      'charges the project.', move.product_id.display_name))
        return super().button_validate()


class StockedOrder(models.Model):
    _inherit = 'mrp.production'

    def _stocked(self):
        return self if self.env.context.get('_fabrication_link') is _LINK else self._controlled()


class StockedWork(models.Model):
    _inherit = 'mrp.workorder'

    def _create_or_update_analytic_entry_for_record(self, value, hours):
        if self.production_id.sudo()._stocked():
            self = self.with_context(_fabrication_stocked=_STOCKED)  # noqa: PLW0642
        return super()._create_or_update_analytic_entry_for_record(value, hours)


class ChargedProject(models.Model):
    _inherit = 'project.project'

    def _get_analytic_distribution(self):
        return {} if self.env.context.get('_fabrication_stocked') is _STOCKED else super()._get_analytic_distribution()


class Forecast(models.Model):
    _inherit = 'jakh.project.forecast'

    fabrication_value = fields.Monetary(
        compute='_fabrication_ahead', compute_sudo=True, groups=FINANCIAL, string='Fabrication still to charge',
        help='Units made and not yet on site, and units still to make at current cost. Purchases for them may already be '
             'in current commitments. Count each cost once.')

    @api.depends('wbs_id')
    def _fabrication_ahead(self):
        demands = self.env['jakh.fabrication.demand'].search([('allocation_id.wbs_id', 'in', self.wbs_id.ids)])
        batches = self.env['jakh.fabrication.release'].search([
            '|', ('demand_id', 'in', demands.ids), ('extra_demand_ids', 'in', demands.ids)])
        shares = {wbs: 0 for wbs in self.wbs_id}
        for batch in batches:
            ahead = batch.waiting_value + batch.remaining_value
            for demand in batch._demands():
                if batch.batch_quantity and demand.wbs_id in shares:
                    shares[demand.wbs_id] += ahead * batch._claimed(demand) / batch.batch_quantity
        for row in self:
            row.fabrication_value = shares.get(row.wbs_id, 0)


class CostQuality(models.Model):
    _inherit = 'jakh.data.quality.issue'

    kind = fields.Selection(selection_add=[('fabrication_correct', 'Fabricated units: journals behind stock value'),
                                           ('fabrication_charge', 'Fabricated units: losses waiting for Finance'),
                                           ('fabrication_reject', 'Rejected units still carried at cost'),
                                           ('fabrication_review', 'Fabricated units: check accounts and valuation')])

    @api.model
    def _jakh_quality_queries(self):
        return super()._jakh_quality_queries() + [SQL("""
            SELECT cost.release_id::bigint * 100 + 21, 'fabrication_' || MIN(cost.status), cost.company_id, cost.project_id,
                   NULL::integer, CURRENT_DATE, MIN(made.name)::varchar, 'jakh.fabrication.release'::varchar, cost.release_id,
                   MAX(ABS(cost.difference))
              FROM %s cost
              JOIN jakh_fabrication_release batch ON batch.id = cost.release_id
              JOIN mrp_production made ON made.id = batch.production_id
             WHERE cost.status != 'matched'
             GROUP BY cost.release_id, cost.company_id, cost.project_id""", self.env['jakh.fabrication.cost']._table_sql), SQL("""
            SELECT decision.id::bigint * 100 + 23, 'fabrication_reject', batch.company_id, demand.project_id, NULL::integer,
                   decision.create_date::date, lot.name::varchar, 'jakh.fabrication.inspection'::varchar, decision.id,
                   (SUM(held.quantity) * COALESCE((product.standard_price ->> batch.company_id::varchar)::numeric, 0))
              FROM jakh_fabrication_inspection decision
              JOIN jakh_fabrication_release batch ON batch.id = decision.release_id
              JOIN jakh_fabrication_demand demand ON demand.id = batch.demand_id
              JOIN stock_lot lot ON lot.id = decision.lot_id
              JOIN product_product product ON product.id = lot.product_id
              JOIN stock_quant held ON held.lot_id = lot.id AND held.quantity > 0
              JOIN stock_location place ON place.id = held.location_id AND place.usage = 'internal'
             WHERE decision.result = 'reject'
             GROUP BY decision.id, batch.id, demand.id, lot.id, product.id
            HAVING SUM(held.quantity) * COALESCE((product.standard_price ->> batch.company_id::varchar)::numeric, 0) >= 0.005""")]
