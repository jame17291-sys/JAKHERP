"""One controlled fabrication batch for compatible approved allocations."""
import math
import time
from decimal import Decimal, ROUND_HALF_UP
from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import (
    refuse_read_only, require_role, lock_records, form_action,
)
from .access import _LINK, authorise, require_fabrication


class Release(models.Model):
    _name = 'jakh.fabrication.release'
    _inherit = ['mail.thread']
    _description = 'Fabrication release'
    _rec_name = 'drawing'
    _rec_names_search = ['mark', 'drawing']
    _order = 'id desc'
    _check_company_auto = True

    demand_id = fields.Many2one('jakh.fabrication.demand', required=True, check_company=True,
                                ondelete='restrict', string='Fabrication request')
    extra_demand_ids = fields.Many2many(
        'jakh.fabrication.demand', 'jakh_fab_batch_demand_rel', 'release_id', 'demand_id',
        check_company=True, string='Additional requests')
    batch_quantity = fields.Float(compute='_batch_quantity', string='Batch quantity',
                                  digits=(16, 6), min_display_digits=2, store=True)

    @api.depends('demand_id.quantity', 'extra_demand_ids.quantity')
    def _batch_quantity(self):
        for row in self:
            row.batch_quantity = math.fsum(quantity for _demand, _line, quantity in row._claims())

    def _demands(self):
        self.ensure_one()
        return self.demand_id | self.extra_demand_ids

    def _lock_batch_inputs(self, values):
        # Lock before INSERT. Foreign keys otherwise acquire competing KEY SHARE
        # locks on the same demand and both writers can deadlock on escalation.
        ids = set(self.demand_id.ids + self.extra_demand_ids.ids) if self else set()
        for vals in values:
            primary = vals.get('demand_id', self.env.context.get('default_demand_id'))
            if primary:
                ids.add(primary)
            for command in vals.get('extra_demand_ids') or []:
                if not isinstance(command, (list, tuple)) or not command:
                    raise AccessError(_('Select existing approved fabrication requests.'))
                if command[0] == Command.SET and len(command) == 3 and isinstance(command[2], (list, tuple)):
                    ids.update(command[2])
                elif command[0] in (Command.LINK, Command.UNLINK) and len(command) >= 2:
                    ids.add(command[1])
                elif command[0] != Command.CLEAR:
                    raise AccessError(_('Select existing approved fabrication requests.'))
        if any(type(key) is not int or key <= 0 for key in ids):
            raise AccessError(_('Select existing approved fabrication requests.'))
        requests = self.env['jakh.fabrication.demand'].browse(sorted(ids))
        if len(requests.exists()) != len(ids):
            raise UserError(_('Select existing approved fabrication requests.'))
        lock_records(requests, budget=True)

    def _check_batch(self):
        self.ensure_one()
        primary = self.demand_id
        sources = self._demands().sorted('id')
        if not primary or primary in self.extra_demand_ids:
            raise UserError(_('Use each fabrication request only once.'))
        sources.check_access('read')
        self, sources = self.sudo(), sources.sudo()  # noqa: PLW0642
        primary = self.demand_id
        # Touch all source rows in the same order, including the primary. A concurrent
        # second batch must retry with a new snapshot before claiming any of them.
        lock_records(sources, budget=True)
        self._check_claims()
        for source in sources:
            if (source.company_id != primary.company_id or source.project_id != primary.project_id
                    or source.wbs_id != primary.wbs_id or source.uom_id != primary.uom_id
                    or source.allocation_id.contract_id != primary.allocation_id.contract_id):
                raise UserError(_('Choose requests for the same contract, project, cost code and unit.'))
            source.allocation_id._check_fabrication_source(review=True)

    def _shortage_shares(self, quantity, unit):
        # Round cumulative boundaries so every stock unit is assigned exactly once.
        sources = self._demands().sorted('id')
        total = Decimal(str(unit.round(quantity)))
        counted = unit == self.env.ref('uom.product_uom_unit') and total == total.to_integral_value()
        weight = assigned = Decimal(0)
        claimed = {source: Decimal(str(self._claimed(source))) for source in sources}
        denominator = sum(claimed.values())
        for source in sources:
            weight += claimed[source]
            boundary = total * weight / denominator
            if source == sources[-1]:
                target = total
            elif counted:
                target = boundary.to_integral_value(rounding=ROUND_HALF_UP)
            else:
                target = Decimal(str(unit.round(float(boundary))))
            if target > assigned:
                yield source.contract_line_id, float(target - assigned)
            assigned = target

    company_id = fields.Many2one(related='demand_id.company_id', store=True)
    project_id = fields.Many2one(related='demand_id.project_id')
    bom_id = fields.Many2one('mrp.bom', required=True, check_company=True, ondelete='restrict',
                             string='Bill of materials')
    valid_from = fields.Date(string='Revision valid from', tracking=True)
    valid_until = fields.Date(string='Revision valid through', tracking=True)
    drawing = fields.Char(string='Drawing revision', readonly=True)
    revision_id = fields.Many2one('jakh.document.revision', check_company=True,
                                  ondelete='restrict',string='Construction drawing')
    trade = fields.Selection([('aluminium','Aluminium'),('steel','Steel'),('precast','Precast'),
                              ('joinery','Joinery'),('mep','MEP')],default='aluminium',
                             required=True,string='Trade')
    specification = fields.Char(string='Section, mix, finish or system')
    depth_mm = fields.Float(string='Thickness (mm)')
    mass_kg = fields.Float(string='Unit mass (kg)')
    total_mass = fields.Float(compute='_area',store=True,string='Total mass (kg)')
    volume = fields.Float(compute='_area',store=True,string='Gross volume (m³)')
    mark = fields.Char(required=True, string='Panel mark')
    width_mm = fields.Float(required=True, string='Width (mm)')
    height_mm = fields.Float(required=True, string='Height (mm)')
    area = fields.Float(compute='_area', store=True, string='Total area (m²)')
    signature = fields.Json(readonly=True)
    production_id = fields.Many2one('mrp.production', readonly=True, check_company=True,
                                   ondelete='restrict', string='Production order')
    submitted_by = fields.Many2one('res.users', readonly=True, copy=False, string='Submitted by')
    approved_by = fields.Many2one('res.users', readonly=True, string='Approved by')
    approved_on = fields.Datetime(readonly=True, copy=False, string='Approved on')
    inspected_by = fields.Many2one('res.users', readonly=True, string='Inspected by')
    evidence = fields.Char(string='Inspection reference')
    state = fields.Selection([('draft','Engineering'), ('review','Awaiting approval'),
                              ('work','Production'), ('change','Change review'), ('released','Quality released')],
                             default='draft', readonly=True, required=True, tracking=True, string='Stage')
    _inputs = {'criteria','share_ids','valid_from','valid_until','extra_demand_ids','promised','demand_id','revision_id','trade','depth_mm','specification','mass_kg','mark','width_mm','height_mm','bom_id','consumption_id'}

    @api.depends('width_mm','height_mm','depth_mm','mass_kg','batch_quantity')
    def _area(self):
        for row in self:
            row.total_mass = row.mass_kg * row.batch_quantity
            row.area = row.width_mm * row.height_mm * row.batch_quantity / 1000000
            row.volume = row.area * row.depth_mm / 1000

    @api.depends('mark', 'drawing')
    def _compute_display_name(self):
        """Several batches can share one drawing, and a draft has none yet. The mark tells them apart."""
        for row in self:
            row.display_name = ' · '.join(filter(None, (row.mark, row.drawing)))

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_manager', 'group_production'])
        if any(set(v) - self._inputs for v in vals_list) or any(
                'default_'+name in self.env.context for name in set(self._fields)-self._inputs):
            raise AccessError(_('Release decisions are controlled by workflow.'))
        if ({'default_extra_demand_ids', 'default_share_ids'} & set(self.env.context)
                or any(vals.get('share_ids') for vals in vals_list)):
            raise AccessError(_('Select existing approved fabrication requests.'))
        self._lock_batch_inputs(vals_list)
        rows = super().create(vals_list)
        for row in rows:
            row._sync_shares()
            row._check_batch()
        return rows

    def _set_change(self, vals):
        return super().write(vals)

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        for row in self:
            if row.state in ('work', 'released') and not row.accepted_by and vals and set(vals) <= {'change_reason', 'built_action'}:
                require_fabrication(self.env, ['group_manager', 'group_production'])
                continue
            if row.state == 'work':
                require_role(self.env,['group_quality'])
                from .workshop import WORKSHOP
                if row.own_cleared and (set(vals) & (WORKSHOP | {'process_ref'})):
                    raise AccessError(_('Inspection history is read-only.'))
                if self.env.user in row._engineers():
                    raise AccessError(_('An independent inspector is required.'))
            elif row.state == 'released':
                require_role(self.env, ['group_project_manager'])
                if self.env.user in row.inspected_by | row._engineers():
                    raise AccessError(_('An independent site receiver is required.'))
            else:
                require_fabrication(self.env, ['group_manager', 'group_production'])
            allowed = set()
            if row.state == 'draft':
                allowed = self._inputs - {'demand_id'} - ({'extra_demand_ids', 'share_ids', 'trade'} if row._has_units() else set())
            elif row.state == 'work':
                if row.checked_by or not row.remaining:
                    allowed = {'evidence', 'process_ref'} | WORKSHOP
                else:
                    allowed = {'check_reference'}
            elif row.state == 'released' and not row.accepted_by:
                allowed = {'acceptance'}
            if set(vals) - allowed:
                raise AccessError(_('Release decisions are controlled by workflow.'))
        if any(command[0] != Command.UPDATE for command in vals.get('share_ids') or []):
            raise AccessError(_('Planned shares are filled in by the batch.'))
        if {'extra_demand_ids', 'share_ids'} & set(vals):
            self._lock_batch_inputs([vals])
        result = super().write(vals)
        if {'extra_demand_ids', 'share_ids'} & set(vals):
            for row in self:
                row._sync_shares()
                row._check_batch()
        return result

    def _drawing(self):
        self.ensure_one()
        rev = self.revision_id
        doc = rev.document_id
        if (not rev or doc.kind != 'drawing' or rev.project_id != self.project_id
                or (doc.wbs_id and doc.wbs_id != self.demand_id.wbs_id)
                or rev.state != 'approved' or doc.current_revision_id != rev
                or not rev.issued_for_construction or not rev.attachment_ids
                or (doc.effective_date and doc.effective_date > fields.Date.context_today(self))):
            raise UserError(_('Use the current approved construction drawing for this scope.'))
        return doc.code + ' / ' + rev.name

    def _snapshot(self):
        """The whole recipe. Odoo hides operations from some roles, and a partial copy would never match."""
        self = self.sudo()  # noqa: PLW0642
        self.ensure_one()
        b = self.bom_id.with_context(lang='en_US')
        return [self._drawing(), self.revision_id.id, b.id, b.code, b.active, b.type, str(b.write_date), b.product_id.id, b.product_qty, b.uom_id.id, b.extra_cost,
                [[l.id, l.product_id.id, l.product_qty, l.uom_id.id, str(l.write_date)]
                 for l in b.bom_line_ids],
                [[op.id, op.workcenter_id.id, op.name, op.sequence, op.time_mode, op.time_cycle_manual, op.cost_mode, str(op.write_date)] for op in b.operation_ids]] + self._remnant_revision()

    def _authors(self):
        """Whoever wrote or submitted the current engineering. None of them approves it."""
        return self.create_uid | self.submitted_by | self.approved_by

    def _engineers(self):
        """Everyone who engineered any revision of this batch. None of them inspects it."""
        return self._authors()

    def _open_stage(self):
        """Replacement work may continue after release, until the site has accepted the batch."""
        return 'released' if self.state == 'released' and not self.accepted_by else 'work'

    def _check_stage(self, stage):
        self.ensure_one()
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        if self.recalled:
            raise UserError(_('This fabrication lot is on quality hold.'))
        self._check_batch()
        if self.state != stage or (stage != 'draft' and self.signature != self._snapshot()):
            raise UserError(_('Check the release stage and approved BOM revision.'))

    def _check_effective_dates(self, approving=False):
        today = fields.Date.context_today(self.with_context(tz=self.company_id.tz or 'UTC'))
        if ((self.valid_until and self.valid_from and self.valid_until < self.valid_from)
                or (self.valid_until and self.valid_until < today)
                or (approving and self.valid_from and today < self.valid_from)):
            raise UserError(_('Check the revision dates before starting production.'))

    def action_submit(self):
        self = authorise(self, ['group_manager', 'group_production'])  # noqa: PLW0642
        self._check_stage('draft')
        self._check_effective_dates()
        self._check_new_revision()
        b = self.bom_id.with_context(lang='en_US')
        if (not b.active or b.type != 'normal' or not b.product_id.is_storable
                or b.product_id.tracking != 'lot' or not b.bom_line_ids or not b.operation_ids or not b.code
                or b.uom_id != self.demand_id.uom_id or b.product_id.uom_id != b.uom_id
                or not all(math.isfinite(n) and n > 0 for n in (self.width_mm,self.height_mm))
                or not (self.specification or '').strip() or not self.mark.strip()
                or not all(math.isfinite(n) and n >= 0 for n in (self.depth_mm,self.mass_kg))
                or (self.trade == 'steel' and not self.mass_kg)
                or (self.trade in ('joinery','precast') and not self.depth_mm)):
            raise UserError(_('Use a versioned lot-tracked BOM, matching units and positive dimensions.'))
        return super().write(dict(state='review', drawing=self._drawing(), signature=self._snapshot(), submitted_by=self.env.uid))

    def action_revise(self):
        self = authorise(self, ['group_manager', 'group_production'])  # noqa: PLW0642
        lock_records(self, touch=True)
        self._check_batch()
        if self.state != 'review':
            raise UserError(_('Check the release stage and approved BOM revision.'))
        return super().write(dict(state='draft', drawing=False, signature=False, submitted_by=False))

    def action_approve(self):
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        if self.production_id and self.state in ('work', 'released'):
            return form_action(self.production_id)
        self._check_stage('review')
        self._check_effective_dates(approving=True)
        if self.env.user in self._authors():
            raise AccessError(_('An independent approver is required.'))
        self._check_new_revision()
        self.bom_id._check_bom_cycle()
        values = dict(state='work', approved_by=self.env.uid, approved_on=fields.Datetime.now())
        if self.demand_id.uom_id.compare(self.remaining, 0) > 0:
            mo = self._start_order(self.remaining)
            self._carry_time(mo)
            values['production_id'] = mo.id
        elif self.inspected_by:
            # Every unit was built and released before the change. Nothing is left to make or inspect again.
            values['state'] = 'released'
        super().write(values)
        return form_action(self.production_id or self)

    def _start_order(self, quantity):
        """The order for the approved quantity, in the group of any units already built."""
        return self._controlled_order(self.bom_id, quantity)

    def _controlled_order(self, bom, quantity, prepare=None, **links):
        """One native order of this batch. Its components come from stock, the batch's own orders or its requisition."""
        if self.production_id:
            links['production_group_id'] = self.production_id.production_group_id.id
        orders = self.env['mrp.production'].with_context(_fabrication_link=_LINK)
        order = orders.create(dict(dict(product_id=bom.product_id.id, bom_id=bom.id, product_qty=quantity,
                                        project_id=self.project_id.id, origin=self.drawing), **links))
        if prepare:
            prepare(order)
        order.action_confirm()
        return self.env['mrp.production'].browse(order.ids)

    check_reference = fields.Char(string='Component inspection')
    checked_by = fields.Many2one('res.users',readonly=True,string='Components checked by')
    checked_lines = fields.Json(readonly=True)

    def _check_orders(self):
        """Buy, inspect and build only what was approved."""
        for holder, orders, quantity in self._buckets():
            self._check_planned(holder, orders, quantity)
            self._check_materials(holder, orders)

    def _check_planned(self, holder, orders, quantity):
        product = holder.bom_id.product_id
        unit = product.uom_id
        if (any(order.product_id != product or order.bom_id != holder.bom_id
                or order.project_id != self.project_id or order.uom_id != unit for order in orders)
                or unit.compare(sum(orders.mapped('product_qty')), quantity) > 0):
            raise UserError(_('Production must match the approved quantity and revision.'))

    def _check_materials(self, holder, orders):
        """Compare the planned components with the approved recipe for the same quantity."""
        if not orders:
            return
        balance = self._planned_components(holder, sum(orders.mapped('product_qty')))
        # A split order rounds each part. Allow one rounding step per order and nothing more.
        step = 10 ** -self.env['decimal.precision'].precision_get('Product Unit')
        steps = dict.fromkeys(balance, step)
        approved = self._approved_alternates(holder)
        for move in orders.move_raw_ids.filtered(lambda move: move.state != 'cancel' and not move.is_scrap):
            part, ratio = move.product_id, 1
            quantity = move.uom_id._compute_quantity(move.product_uom_qty, part.uom_id, round=False)
            if move.fabrication_alternate_id in approved and part == move.fabrication_alternate_id.product_id:
                # An approved alternate counts as the component it replaces.
                part, ratio = move.fabrication_alternate_id.bom_line_id.product_id, move.fabrication_alternate_id.ratio
                steps[part] = max(steps.get(part, step), step + step / ratio)
            balance[part] = balance.get(part, 0) - quantity / ratio
        if any(abs(left) > steps.get(part, step) * (len(orders) - 0.5) for part, left in balance.items()):
            raise UserError(_('Components must match the approved bill of materials. Request an engineering change for a substitute.'))

    def _approved_alternates(self, holder):
        return holder.bom_id.fabrication_alternate_ids

    def _planned_components(self, holder, quantity):
        """The approved components for this quantity, in the stock unit of each."""
        bom, planned = holder.bom_id, {}
        quantity = bom.product_id.uom_id._compute_quantity(quantity, bom.uom_id, round=False)
        for line, data in bom.explode(bom.product_id, quantity / bom.product_qty, picking_type=bom.picking_type_id)[1]:
            if line.child_bom_id.type != 'phantom' and line.product_id.type == 'consu':
                part = line.product_id
                planned[part] = planned.get(part, 0) + line.uom_id._compute_quantity(data['qty'], part.uom_id, round=False)
        return planned

    def _component_check(self, holder, orders, requests):
        """The exact lots an inspector accepts for one quantity, once its purchases have arrived."""
        self._check_orders()
        reference = (holder.check_reference or '').strip()
        if any(item['reference'] == reference for item in holder.check_log or []):
            raise UserError(_('Use a new inspection reference.'))
        moves = orders.move_raw_ids.filtered(lambda m: m.state != 'cancel')
        for request in (requests | self.scraps.shortage_id).filtered(lambda row: row.state != 'cancelled'):
            wanted = moves.product_id & request.line_ids.product_id
            po = request.purchase_order_id
            if wanted and (not po or po.state not in ('purchase','done')
                    or any(l.uom_id.compare(l.qty_received,l._jakh_expected_quantity())<0 for l in po.order_line
                           if not l.display_type and l.product_id in wanted)):
                raise UserError(_('Receive the component order before inspection.'))
        waiting = moves.filtered(lambda m: m.state != 'done')
        if (not reference or not waiting
                or any(m.state!='assigned' or m.uom_id.compare(m.product_uom_qty,m.quantity) for m in waiting)):
            raise UserError(_('Inspect the reserved components before production.'))
        if any(line.product_id.tracking in ('lot', 'serial') and not line.lot_id for line in moves.move_line_ids):
            raise UserError(_('Choose the lot of every tracked component before inspection.'))
        for move in moves.filtered('bom_line_id.fabrication_bom_id'):
            lots = move.move_line_ids.lot_id
            if lots - lots._made_to(move.bom_line_id.fabrication_bom_id):
                raise UserError(_('Use %s made to the approved recipe.', move.product_id.display_name))
        return [[l.product_id.id, l.uom_id.id, l.lot_id.id, l.quantity] for l in moves.move_line_ids.sorted('id')]

    def action_check(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        self._check_stage('work')
        if self.checked_by or not self.remaining:
            return True
        if self.env.user in self._engineers():
            raise UserError(_('Inspect the reserved components before production.'))
        lines = self._component_check(self, self._workshop_orders(), self.shortage_id)
        return super().write(dict(checked_by=self.env.uid,checked_lines=lines))

    def action_release(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        self._check_stage('work')
        if self.env.user in self._engineers():
            raise AccessError(_('An independent inspector is required.'))
        rejected = self.inspections.filtered(lambda item: item.result == 'reject').lot_id
        for holder, orders, quantity in self._unit_buckets():
            if not orders and not quantity:
                continue
            lots = self.env['stock.lot'].union(orders._fabrication_lots())
            # A quantity that was rejected outright has nothing left to clear.
            if not orders or lots - rejected:
                self._require_evidence(holder, lots - rejected)
            if (not holder.checked_by or not (self.evidence or '').strip() or not orders
                    or any(m.state != 'done' or m.bom_id != holder.bom_id or m.project_id != self.project_id
                           or m.product_id != self.bom_id.product_id for m in orders)
                    or self.demand_id.uom_id.compare(sum(orders.mapped('qty_produced')), quantity)):
                raise UserError(_('Complete the approved quantity and record inspection evidence.'))
        return super().write(dict(state='released', inspected_by=self.env.uid))

    shortage_id = fields.Many2one('jakh.purchase.request', string='Component requisition',
                                  readonly=True, ondelete='restrict', check_company=True)
    consumption_id = fields.Many2one('stock.location', string='Site consumption',
                                     check_company=True, ondelete='restrict')
    issues = fields.Many2many('jakh.material.request', string='Site demands', readonly=True)
    accepted_by = fields.Many2one('res.users', string='Accepted by', readonly=True)
    acceptance = fields.Char(string='Site inspection reference')

    def action_shortage(self):
        require_role(self.env,['group_manager'])
        self._check_stage('work')
        batch = authorise(self, ['group_manager'])
        if self.shortage_id and not batch.shortage_id._jakh_may_buy_again():
            return form_action(self.shortage_id)
        made = batch._make_parts()
        # Sub-assemblies started now, or whose requisition was cancelled or closed, are bought for together.
        parts = batch.parts.filtered(lambda part: part.open and (not part.shortage_id or part.shortage_id._jakh_may_buy_again()))
        earlier, orders = batch.shortage_id | parts.shortage_id, batch._workshop_orders()
        for part in parts:
            orders |= part._workshop_orders()
        # What an earlier revision ordered and nobody cancelled arrives for this batch. Do not buy it twice.
        limits = {product: (math.inf, batch._outstanding(product, batch.earlier_requests))
                  for product in orders.move_raw_ids.product_id} if batch.earlier_requests else None
        request = self._requisition(orders, batch.production_id.name, limits=limits, required=not made)
        if not request:
            return batch.with_env(self.env).action_parts()
        super().write(dict(shortage_id=request.id))
        for part in parts:
            part._set_change(dict(shortage_id=request.id))
        batch._keep_requisition(earlier)
        return form_action(request)

    def _requisition(self, orders, name, limits=None, required=True):
        """One draft requisition for what these orders still lack after reserving stock.

        ``limits`` buys single products again: (most to buy, already on order) in the stock unit."""
        self._check_orders()
        orders = orders.filtered(lambda m: m.state not in ('done','cancel'))
        orders.action_assign()
        lines = []
        for move in orders.move_raw_ids.filtered(lambda m: m.state not in ('done','cancel')):
            if move.bom_line_id.sudo().fabrication_bom_id or move.product_id == move.raw_material_production_id.product_id:
                continue  # Made in the batch, not bought.
            missing = move.product_uom_qty - move.quantity
            if limits is not None:
                most, ordered = limits.get(move.product_id, (0, 0))
                lacking = move.uom_id._compute_quantity(missing, move.product_id.uom_id, round=False)
                bought = min(most, max(0, lacking - ordered))
                if move.product_id in limits:
                    limits[move.product_id] = (most - bought, max(0, ordered - lacking))
                missing = move.product_id.uom_id._compute_quantity(bought, move.uom_id, round=False)
            if move.uom_id.compare(missing,0) > 0:
                lines.extend(Command.create(dict(
                    name=move.product_id.display_name, product_id=move.product_id.id,
                    uom_id=move.uom_id.id, quantity=share,
                    contract_line_id=boq.id)) for boq, share in self._shortage_shares(missing, move.uom_id))
        if not lines and not required:
            return self.env['jakh.purchase.request']
        if not lines:
            raise UserError(_('No component shortage remains.'))
        return self.env['jakh.purchase.request'].create(dict(
            name=name, project_id=self.project_id.id, wbs_id=self.demand_id.wbs_id.id,
            material_plan_reference=self.drawing, line_ids=lines))

    def action_site(self):
        require_role(self.env,['group_manager'])
        self._check_stage('released')
        if not self.issues:
            if not self.consumption_id or self.consumption_id.usage != 'inventory':
                raise UserError(_('Choose a site consumption location.'))
            demands = self.env['jakh.material.request'].create([dict(
                name=self.display_name + ' / ' + line.location_id.display_name,
                project_id=self.project_id.id, wbs_id=self.demand_id.wbs_id.id,
                contract_line_id=line.allocation_id.contract_line_id.id,
                location_id=line.location_id.id, product_id=self.bom_id.product_id.id,
                quantity=quantity, source_location_id=self.sudo()._workshop_place().id,
                consumption_location_id=self.consumption_id.id, reason=self.evidence)
                for _demand, line, quantity in self._claims()])
            super().write(dict(issues=[Command.set(demands.ids)]))
        return dict(type='ir.actions.act_window', res_model='jakh.material.request',
                    view_mode='list,form', domain=[('id','in',self.issues.ids)])

    def action_accept(self):
        self = authorise(self, ['group_project_manager'])  # noqa: PLW0642
        self._check_stage('released')
        if self.accepted_by:
            return True
        if self.env.user in self.inspected_by | self._engineers():
            raise AccessError(_('An independent site receiver is required.'))
        if self.open_cases:
            raise UserError(_('Close the open non-conformance reports of this batch before site acceptance.'))
        if not self.acceptance or not self.acceptance.strip() or not self.issues:
            raise UserError(_('Record site inspection after all allocated issues are complete.'))
        lots = self._site_lots()
        for _demand, line, quantity in self._claims():
            issue = self.issues.filtered(lambda r: r.location_id == line.location_id
                                         and r.contract_line_id == line.allocation_id.contract_line_id)
            if (len(issue)!=1 or issue.state!='done' or issue.product_id != self.bom_id.product_id
                    or issue.uom_id.compare(issue.quantity, quantity)
                    or any(l.lot_id not in lots for l in issue.picking_ids.move_ids.filtered(
                        lambda m:m.state=='done').move_line_ids)):
                raise UserError(_('Record site inspection after all allocated issues are complete.'))
        return super().write(dict(accepted_by=self.env.uid))


class QualityHold(models.Model):
    _inherit = 'stock.move.line'

    def _action_done(self):
        # Denial-only existence check must include holds invisible to warehouse operators.
        leaving = self.filtered(lambda l: l.location_id.usage in ('internal', 'transit') and l.quantity > 0 and l.lot_id)
        if leaving and leaving._held_on_leaving():
            raise UserError(_('This fabrication lot is on quality hold.'))
        return super()._action_done()

    def _held_on_leaving(self):
        return self._held_fabrication_lots(self.lot_id)

    @api.model
    def _held_fabrication_lots(self, lots):
        self.env['jakh.fabrication.release'].flush_model(['production_id','state','recalled'])
        self.env['jakh.fabrication.inspection'].flush_model(['release_id','lot_id','result'])
        self.env['stock.move.line'].flush_model(['lot_id','move_id'])
        self.env['stock.move'].flush_model(['production_id','is_scrap'])
        self.env['mrp.production'].flush_model(['production_group_id', 'fabrication_replacement_id', 'fabrication_part_id', 'fabrication_relabel_id'])
        self.env['jakh.fabrication.relabel'].flush_model(['replacement_id'])
        self.env.cr.execute("""
            SELECT l.lot_id, r.recalled
                OR EXISTS (SELECT 1 FROM jakh_fabrication_inspection q
                    WHERE q.release_id=r.id AND q.lot_id=l.lot_id AND q.result='reject')
                OR (p.fabrication_part_id IS NULL AND (r.state!='released' OR (COALESCE(p.fabrication_replacement_id, relabel.replacement_id) IS NOT NULL AND m.product_id=root.product_id))
                AND NOT EXISTS (SELECT 1 FROM jakh_fabrication_inspection q
                    WHERE q.release_id=r.id AND q.lot_id=l.lot_id AND q.result='pass'))
            FROM stock_move_line l
            JOIN stock_move m ON m.id=l.move_id
            JOIN mrp_production p ON p.id=m.production_id
            JOIN mrp_production root ON root.production_group_id=p.production_group_id
            JOIN jakh_fabrication_release r ON r.production_id=root.id
            LEFT JOIN jakh_fabrication_relabel relabel ON relabel.id=p.fabrication_relabel_id
            WHERE l.lot_id=ANY(%s) AND m.is_scrap IS NOT TRUE
            ORDER BY r.id FOR SHARE OF r
        """,[lots.ids])
        return {lot_id for lot_id, held in self.env.cr.fetchall() if held}


class FabricationReservation(models.Model):
    _inherit = 'stock.quant'

    def _gather(self, product_id, location_id, lot_id=None, package_id=None, owner_id=None, strict=False, qty=0):
        quants = super()._gather(product_id, location_id, lot_id, package_id, owner_id, strict, qty)
        # Leave counts, unreservations and inbound receipts unchanged.
        if qty > 0 and quants:
            # Native skip-locked updates may create a second quant during a race.
            # Serialize only competing claims on active fabrication inputs.
            self.env.cr.execute('''
                SELECT q.id FROM stock_quant q WHERE q.id=ANY(%s)
                AND EXISTS (
                    SELECT 1 FROM stock_move m
                    JOIN mrp_production p ON p.id=m.raw_material_production_id
                    JOIN mrp_production root ON root.production_group_id=p.production_group_id
                    JOIN jakh_fabrication_release r ON r.production_id=root.id
                    WHERE r.state IN ('work','released') AND m.product_id=q.product_id AND r.company_id=q.company_id
                    AND m.state NOT IN ('done','cancel'))
                ORDER BY q.id FOR NO KEY UPDATE OF q
            ''', [quants.ids])
            self.env.cr.fetchall()
        if qty > 0 and quants and product_id.tracking == 'lot':
            lots = quants.lot_id
            if lots:
                held = self.env['stock.move.line']._held_fabrication_lots(lots)
                if held:
                    quants = quants.filtered(lambda q: q.lot_id.id not in held)
        return quants


class Production(models.Model):
    _inherit = 'mrp.production'

    def _fabrication_releases(self):
        # Match the root plus all backorders. The query only identifies controlled
        # orders. Access to the corresponding release is checked in the caller's ORM.
        groups = self.production_group_id
        if groups:
            self.env['jakh.fabrication.release'].flush_model(['production_id'])
            self.flush_model(['production_group_id'])
            self.env.cr.execute("""
                SELECT r.id FROM jakh_fabrication_release r
                JOIN mrp_production p ON p.id=r.production_id
                WHERE p.production_group_id=ANY(%s) ORDER BY r.id
            """,[groups.ids])
            return self.env['jakh.fabrication.release'].browse(
                [row[0] for row in self.env.cr.fetchall()])
        return self.env['jakh.fabrication.release']

    def button_mark_done(self):
        # Check the entered quantity before the native split wizard can redistribute it.
        for release in self._fabrication_releases():
            release.check_access('read')
            for order in self & release.sudo().production_id.production_group_id.production_ids:
                order.workorder_ids._check_engineering_hold()
                release.sudo()._check_remnant_moves(order.sudo())
        return super().button_mark_done()

    def _post_inventory(self, cancel_backorder=False):
        releases = self._fabrication_releases()
        for release in releases if not self._only_renumbers() else ():
            release = authorise(release, ['group_manager', 'group_production'])
            release._check_stage(release._open_stage())
            for holder, orders, quantity in release._buckets():
                if self & orders:
                    self.sudo()._check_fabrication_post(release, holder, orders, quantity)
        if releases:
            self.sudo()._wait_for_receipts()
        return super()._post_inventory(cancel_backorder=cancel_backorder)

    def _wait_for_receipts(self):
        """Odoo dates stock to the second and values equal dates by record number. An order has its number before
        the goods received for it, so goods received and used in one second would be used at no cost."""
        used = self.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel')).product_id
        used = used.filtered(lambda product: product.cost_method != 'standard')
        if not used:
            return
        self.env['stock.move'].flush_model(['product_id', 'company_id', 'state', 'date'])
        self.env.cr.execute("""
            SELECT 1 FROM stock_move WHERE product_id=ANY(%s) AND company_id=ANY(%s) AND state='done' AND date=%s LIMIT 1
        """, [used.ids, self.company_id.ids, fields.Datetime.now()])
        if self.env.cr.fetchone():
            time.sleep(1.01 - time.time() % 1)

    def _only_renumbers(self):
        """True while units only change their lot number. That workflow has its own checks."""
        return False

    def _check_fabrication_post(self, release, holder, orders, quantity):
        """Post one approved quantity from the components accepted for it, and no more."""
        if not holder.checked_by:
            raise UserError(_('Inspect the reserved components before production.'))
        (self & orders)._check_replacement_lot()
        balances = {}
        for product, unit, lot, qty in holder.checked_lines:
            key = product,unit,lot
            balances[key] = balances.get(key,0) + qty
        for line in orders.move_raw_ids.filtered(lambda m:m.state != 'cancel').move_line_ids:
            key = line.product_id.id,line.uom_id.id,line.lot_id.id
            balances[key] = balances.get(key,0) - line.quantity
        if any(self.env['uom.uom'].browse(unit).compare(qty,0)
               for (_,unit,_),qty in balances.items()):
            raise UserError(_('Inspect the reserved components before production.'))
        for order in self & orders:
            release._check_remnant_moves(order)
            # AVCO skips receipts dated at or before a manual price reset.
            # Decline an ambiguous posting without changing the accounting date.
            if order.product_id.cost_method == 'average':
                self.env['product.value'].flush_model(['product_id','company_id','move_id','date'])
                self.env.cr.execute('''
                    SELECT 1 FROM product_value
                     WHERE product_id=%s AND company_id=%s AND move_id IS NULL
                       AND date >= %s LIMIT 1
                ''', [order.product_id.id,order.company_id.id,fields.Datetime.now()])
                if self.env.cr.fetchone():
                    raise UserError(_('Post production after the latest manual valuation time. Check the effective date before retrying.'))
            if order.uom_id.compare(order.qty_producing, order.product_qty) > 0:
                raise UserError(_('Production must match the approved quantity and revision.'))
        release._check_planned(holder, orders, quantity)
        release._check_materials(holder, orders)
