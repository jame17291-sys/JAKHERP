"""Live source drill-downs. No new cost or stock postings."""
from odoo import api, fields, models
from odoo.addons.jakh_operations.models.procurement import lock_records
from .access import authorise


class ReleaseReport(models.Model):
    _inherit = 'jakh.fabrication.release'

    schedule_risk = fields.Boolean(compute='_schedule', compute_sudo=True, string='Finish after required date')
    scheduled_end = fields.Datetime(compute='_schedule', compute_sudo=True,string='Last scheduled finish')
    conflicts = fields.Integer(compute='_schedule', compute_sudo=True,string='Work orders with conflicts')
    unscheduled = fields.Integer(compute='_schedule', compute_sudo=True,string='Unscheduled operations')
    remaining_hours = fields.Float(compute='_schedule', compute_sudo=True,string='Open planned hours')

    @api.depends('promised', 'company_id.tz',
                 'production_id.production_group_id.production_ids.workorder_ids.workcenter_id.resource_id.tz',
                 'production_id.production_group_id.production_ids.workorder_ids.leave_id',
                 'production_id.production_group_id.production_ids.workorder_ids.date_finished','production_id.production_group_id.production_ids.workorder_ids.state',
                 'production_id.production_group_id.production_ids.workorder_ids.duration_expected')
    def _schedule(self):
        for row in self:
            active = row.orders.workorder_ids.filtered(lambda op: op.state not in ('done','cancel'))
            row.scheduled_end = max(filter(None, active.mapped('date_finished')), default=False)
            # Evaluate each slot in its own work centre's time zone, independent of the viewer.
            row.schedule_risk = bool(row.promised and any(
                fields.Datetime.context_timestamp(
                    op.with_context(tz=op.workcenter_id.resource_id.tz or row.company_id.tz or 'UTC'),
                    op.date_finished).date() > row.promised
                for op in active if op.leave_id and op.date_finished))
            row.unscheduled = len(active.filtered(lambda op: not op.leave_id))
            row.remaining_hours = sum(active.mapped('duration_expected')) / 60
            row.conflicts = len(active.filtered('has_conflicts'))

    blocked_starts = fields.Integer(compute='_blocked_starts', compute_sudo=True, string='Starts during downtime')

    def _blocked_starts(self):
        for release in self:
            release.blocked_starts = len(release._downtime_operations())

    def _downtime_operations(self):
        self.ensure_one()
        ops = self.orders.workorder_ids.filtered(
            lambda op: op.leave_id and op.date_start and op.state in ('ready', 'blocked'))
        if not ops:
            return ops
        # Read only the overlap, never private leave details or unrelated personnel.
        self.env['resource.calendar.leaves'].flush_model(
            ['resource_id', 'calendar_id', 'count_as', 'date_from', 'date_to'])
        ops.flush_recordset(['workcenter_id', 'leave_id'])
        ops.workcenter_id.flush_recordset(['resource_id', 'resource_calendar_id'])
        self.env.cr.execute("""
            SELECT DISTINCT op.id FROM mrp_workorder op
            JOIN mrp_workcenter wc ON wc.id = op.workcenter_id
            JOIN resource_calendar_leaves slot ON slot.id = op.leave_id
            JOIN resource_calendar_leaves stop ON stop.count_as = 'absence'
              AND (stop.resource_id = wc.resource_id OR
                   (stop.resource_id IS NULL AND stop.calendar_id = wc.resource_calendar_id))
              AND stop.date_from <= slot.date_from AND stop.date_to > slot.date_from
            WHERE op.id = ANY(%s)
        """, [ops.ids])
        return ops.browse([row[0] for row in self.env.cr.fetchall()])

    def _lock_capacity(self, orders):
        lock_records(orders.sorted('id'), touch=True)
        ops = orders.workorder_ids
        lock_records(ops.sorted('id'), touch=True)
        centres = ops.workcenter_id
        lock_records((centres | centres.alternative_workcenter_ids).sorted('id'), touch=True)

    promised = fields.Date(string='Required on site',index=True)
    orders = fields.Many2many('mrp.production', compute='_execution', compute_sudo=True,string='Manufacturing orders')
    input_lots = fields.Many2many('stock.lot',compute='_execution', compute_sudo=True,string='Component lots')
    output_lots = fields.Many2many('stock.lot',compute='_execution', compute_sudo=True,string='Finished lots')
    completed = fields.Float(compute='_execution', compute_sudo=True,string='Produced units')
    hours = fields.Float(compute='_execution', compute_sudo=True,string='Recorded hours')
    yield_pct = fields.Float(compute='_execution', compute_sudo=True,string='Released yield (%)')
    shortage_count = fields.Integer(compute='_execution', compute_sudo=True,string='Short component lines')
    late = fields.Boolean(compute='_execution', compute_sudo=True,string='Site acceptance overdue')
    currency_id = fields.Many2one(related='company_id.currency_id')
    finished_value = fields.Monetary(compute='_costs', compute_sudo=True,string='Finished stock value',groups='jakh_core.group_finance,jakh_core.group_auditor')
    site_cost = fields.Monetary(compute='_costs', compute_sudo=True,string='Net site cost',groups='jakh_core.group_finance,jakh_core.group_auditor')
    site_gl = fields.Monetary(compute='_costs', compute_sudo=True,string='Site journal balance',groups='jakh_core.group_finance,jakh_core.group_auditor')

    @api.depends('production_id.production_group_id.production_ids.state','cleared','promised','accepted_by',
                 'production_id.production_group_id.production_ids.workorder_ids.duration',
                 'production_id.production_group_id.production_ids.move_raw_ids.quantity',
                 'production_id.production_group_id.production_ids.move_raw_ids.state',
                 'production_id.production_group_id.production_ids.move_raw_ids.move_line_ids.lot_id',
                 'production_id.production_group_id.production_ids.move_finished_ids.state',
                 'production_id.production_group_id.production_ids.move_finished_ids.move_line_ids.lot_id',
                 'production_id.production_group_id.production_ids.move_finished_ids.quantity')
    def _execution(self):
        today=fields.Date.context_today(self)
        # Read every batch's lots together. Otherwise a list asks the database again for each row.
        self.production_id.production_group_id.production_ids.move_finished_ids.move_line_ids.lot_id.mapped('product_id.uom_id')
        for row in self:
            orders=row.production_id.production_group_id.production_ids
            row.orders=orders
            standing=orders._standing()
            raw=standing.move_raw_ids.filtered(lambda m:m.state!='cancel')
            finished=standing.move_finished_ids.filtered(lambda m:m.state=='done' and m.product_id==row.bom_id.product_id)
            consumed = raw.filtered(lambda move: move.state == 'done')
            # A reworked lot goes in and comes out again. It is neither a component nor a second unit.
            consumed -= consumed.filtered(lambda m: m.raw_material_production_id._returns_units()
                                          and m.product_id == m.raw_material_production_id.product_id)
            row.input_lots = consumed.move_line_ids.filtered(lambda line: line.quantity > 0).lot_id
            row.output_lots = self.env['stock.lot'].union(row._made_orders()._fabrication_lots())
            row.completed=sum(m.uom_id._compute_quantity(m.quantity,row.bom_id.uom_id) for m in finished
                              if not m.production_id._returns_units())
            row.hours=sum(orders.workorder_ids.mapped('duration')) / 60
            row.yield_pct=100*(row.cleared-row.received_units+row.given_units)/row.completed if row.completed else 0
            row.shortage_count=len(raw.filtered(lambda m:m.state!='done' and m.uom_id.compare(m.product_uom_qty,m.quantity)>0))
            row.late=bool(row.promised and not row.accepted_by and row.promised<today)

    gross_commitment = fields.Monetary(compute='_purchases', compute_sudo=True, string='Approved purchases', groups='jakh_core.group_finance,jakh_core.group_auditor')
    received_value = fields.Monetary(compute='_purchases', compute_sudo=True, string='Net receipts', groups='jakh_core.group_finance,jakh_core.group_auditor')
    open_commitment = fields.Monetary(compute='_purchases', compute_sudo=True, string='Awaiting receipt', groups='jakh_core.group_finance,jakh_core.group_auditor')
    billed_value = fields.Monetary(compute='_purchases', compute_sudo=True, string='Billed, less credits', groups='jakh_core.group_finance,jakh_core.group_auditor')
    unbilled_value = fields.Monetary(compute='_purchases', compute_sudo=True, string='Received, not billed', groups='jakh_core.group_finance,jakh_core.group_auditor')
    cancelled_commitment = fields.Monetary(compute='_purchases', compute_sudo=True, string='Cancelled commitments', groups='jakh_core.group_finance,jakh_core.group_auditor')

    def _purchase_facts(self):
        caller = self
        self = authorise(self, ['group_finance', 'group_auditor'], 'read')  # noqa: PLW0642
        requests = self._requisitions()
        entries = self.env['jakh.project.control.entry']
        if not requests:
            return entries.with_env(caller.env)
        scope = [('company_id', '=', self.company_id.id), ('project_id', '=', self.project_id.id)]
        commitments = entries.search(scope + [
            ('entry_type', '=', 'commitment'), '|',
            '&', ('source_model', '=', 'jakh.purchase.request.cost'), ('source_id', 'in', requests.cost_ids.ids),
            '&', ('source_model', '=', requests._name), ('source_id', 'in', requests.ids)])
        moves = requests.purchase_order_id.order_line.move_ids
        return (commitments | entries.search(scope + [
            ('entry_type', '=', 'receipt'), ('source_model', '=', 'stock.move'), ('source_id', 'in', moves.ids)])
                ).with_env(caller.env)

    def _requisitions(self):
        """Every requisition raised for this batch, including cancelled ones and those of earlier revisions."""
        return (self.shortage_id | self.earlier_requests | self.replacements.shortage_id | self.scraps.shortage_id
                | self.parts.shortage_id)

    @api.depends('shortage_id.state', 'shortage_id.purchase_order_id.order_line.move_ids.state',
                 'earlier_requests.state', 'earlier_requests.purchase_order_id.order_line.move_ids.state',
                 'replacements.shortage_id.state',
                 'replacements.shortage_id.purchase_order_id.order_line.move_ids.state',
                 'parts.shortage_id.state', 'parts.shortage_id.purchase_order_id.order_line.move_ids.state',
                 'scraps.shortage_id.state',
                 'scraps.shortage_id.purchase_order_id.order_line.move_ids.state')
    def _purchases(self):
        for row in self:
            facts = row._purchase_facts()
            requests = row._requisitions()
            costs = {cost.id: cost.line_id for cost in requests.cost_ids}
            approved = facts.filtered(lambda entry: entry.source_model == 'jakh.purchase.request.cost')
            cancelled = facts.filtered(lambda entry: entry.source_model == requests._name)
            receipts = facts.filtered(lambda entry: entry.entry_type == 'receipt')
            row.gross_commitment = sum(approved.mapped('amount'))
            row.cancelled_commitment = -sum(cancelled.mapped('amount'))
            row.received_value = sum(receipts.mapped('amount'))
            bills = requests.purchase_order_id.order_line.invoice_lines.filtered(lambda line: line.parent_state == 'posted')
            row.billed_value = sum(bills.mapped('balance'))
            row.unbilled_value = max(0, row.received_value - row.billed_value)
            # Match signed quantities by requisition line. An overdelivery cannot cover another line.
            received = {}
            moves = {move.id: move for move in requests.purchase_order_id.order_line.move_ids}
            for entry in receipts:
                move = moves[entry.source_id]
                line = move.purchase_line_id.jakh_request_line_id
                qty = move.uom_id._compute_quantity(entry.quantity, line.uom_id, round=False)
                received[line.id] = received.get(line.id, 0) + qty
            for item in requests.purchase_order_id.order_line.filtered('jakh_closed_quantity'):  # Will not come: no longer awaited.
                received[item.jakh_request_line_id.id] = received.get(item.jakh_request_line_id.id, 0) + item.jakh_closed_quantity
            outstanding = 0
            for entry in approved:
                line = costs[entry.source_id]
                if line.request_id.state != 'cancelled':
                    delivered = min(line.quantity, max(0, received.get(line.id, 0)))
                    outstanding += row.currency_id.round(entry.amount * (1 - delivered / line.quantity))
            row.open_commitment = outstanding

    def action_purchase_facts(self):
        entries = self._purchase_facts()
        entries.check_access('read')
        return dict(type='ir.actions.act_window', res_model=entries._name,
                    view_mode='list,form', domain=[('id', 'in', entries.ids)])

    def _facts(self):
        caller = self
        self = authorise(self, ['group_finance', 'group_auditor'], 'read')  # noqa: PLW0642
        moves=self.env['stock.move'].search([('jakh_material_request_id','in',self.issues.ids),('state','=','done')])
        return self.env['jakh.project.control.entry'].search([
            ('company_id','=',self.company_id.id),('project_id','=',self.project_id.id),
            ('entry_type','=','actual_cost'),('source_model','=','stock.move'),('source_id','in',moves.ids)]).with_env(caller.env)

    @api.depends('production_id.production_group_id.production_ids.move_finished_ids.value',
                 'issues.issued_quantity','issues.state')
    def _costs(self):
        for row in self:
            moves=row.production_id.production_group_id.production_ids.move_finished_ids
            row.finished_value=sum(m.value for m in moves if m.state=='done' and m.product_id==row.bom_id.product_id
                                   and not m.production_id.fabrication_reversal_id)
            row.finished_value-=row.production_id.production_group_id.production_ids._rework_values()[0]
            facts=row._facts()
            row.site_cost=sum(facts.mapped('amount'))
            row.site_gl=sum(facts.account_move_line_id.mapped('balance'))

    def _batch_cost_rows(self):
        """Read the actual posted site movements, including returns, once per BOQ."""
        facts = self._facts().sudo()
        rows = []
        for request in self.sudo()._demands().sorted('id'):
            line = request.contract_line_id
            entries = facts.filtered(lambda entry: entry.contract_line_id == line)
            rows.append((line.code, self._claimed(request), sum(entries.mapped('amount')),
                         sum(entries.account_move_line_id.mapped('balance'))))
        return rows

    def action_journal(self):
        lines=self._facts().sudo().account_move_line_id.with_env(self.env)
        lines.check_access('read')
        return dict(type='ir.actions.act_window',res_model='account.move.line',
                    view_mode='list,form',domain=[('id','in',lines.ids)])

    def action_trace(self):
        self.ensure_one()
        self.check_access('read')
        batch = self.sudo()
        orders=batch.production_id.production_group_id.production_ids
        site=batch.env['stock.move'].search([('jakh_material_request_id','in',batch.issues.ids)])
        lines=(orders.move_raw_ids|orders.move_finished_ids|site).move_line_ids.with_env(self.env)
        lines.check_access('read')
        return dict(type='ir.actions.act_window',res_model='stock.move.line',
                    view_mode='list,form',domain=[('id','in',lines.ids)])


class FabricationPrint(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports() | {'jakh_manufacturing.batch_trace'}
