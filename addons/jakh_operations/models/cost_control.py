"""Cost control by WBS line and cost type (30 October 2026).

- Requisition lines and purchase-order lines carry a cost type (material, labour, equipment,
  subcontract, preliminaries, other); every cost fact in the project-control ledger records it.
- A purchase-order line placed without a requisition can name a released WBS line. Confirming
  the order then records the commitment against it, after a budget check set per company
  (block, warn or off), and its receipts and bills reach cost control like requisitioned ones.
- Each WBS line and BOQ item shows its budget, revised budget, committed, received, actual,
  forecast, variance and a breakdown by cost type.
"""
from decimal import Decimal

from markupsafe import Markup, escape

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_core.models.budget_lines import COST_TYPES
from odoo.addons.jakh_core.workflow import has_server_defaults

COST_FACTS = ('commitment', 'receipt', 'actual_cost')


def _cost_breakdown_row(name, values, currency):
    """Keep the existing exposure basis; make currency-rounded overruns explicit."""
    remaining = values[0] - max(values[1], values[3])
    over_budget = currency.compare_amounts(remaining, 0) < 0 if currency else remaining < 0
    fmt = currency.format if currency else str
    amount = Markup('<strong class="text-danger">%s</strong><br/><span class="text-danger">%s</span>') % (
        fmt(remaining), currency.env._('Over budget') if currency else _('Over budget')) if over_budget else escape(fmt(remaining))
    return Markup('<tr class="%s"><th scope="row">%s</th>%s<td class="text-end">%s</td></tr>') % (
        'table-danger' if over_budget else '', escape(name),
        Markup('').join(Markup('<td class="text-end">%s</td>') % fmt(value) for value in values), amount), over_budget

# How site stores and plant follow a product (31 October 2026): consumables are charged when issued;
# tools counted by quantity and returnables are lent to projects; serialised items are followed one by one.
TRACKING_CLASSES = [
    ('consumable', 'Consumable'), ('quantity_tool', 'Tool counted by quantity'), ('returnable', 'Returnable'),
    ('serialised', 'Tracked by serial number'), ('service', 'Service'),
]


class BudgetExceeded(UserError):
    """A commitment the company's budget check blocks. Callers that tell people without financial data which
    line lacks budget, without its amounts, catch this and nothing else."""


def product_cost_type(product, wbs=None, default=None):
    """Default cost type for a product charged to a WBS line: the product category's cost type (or its
    parent's). Without one, ``default`` if given, else goods are material and purchased services mostly
    subcontracted work. People change it per line (equipment hire, other services).

    A preliminaries WBS line wins over the category (critique 29): what is charged to it takes a cost
    type that line budgets, so its budget and its costs meet by cost type (1 November 2026, review of
    plan M1). That is the product's own cost type when the line budgets it, else the line's only budgeted
    cost type, else preliminaries (a line without budget lines, or one that budgets several other types)."""
    own = (product.categ_id._jakh_cost_type() or default or ('material' if product.type == 'consu' else 'subcontract')
           if product else default or 'other')
    if wbs and wbs.jakh_is_prelims:
        budgeted = set(wbs.sudo().budget_line_ids.mapped('cost_type'))
        if own in budgeted:
            return own
        return budgeted.pop() if len(budgeted) == 1 else 'preliminaries'
    return own


def line_cost_type(product, wbs, current=False):
    """The cost type a requisition or purchase-order line takes, keeping one a person chose. A value
    the product defaults to on some WBS line (its own cost type, or preliminaries) is a default, so it
    follows the line's product and WBS line, whichever is picked first; any other value stays. A line
    still being entered has no product yet and waits for one. A cost type a preliminaries line gave from
    its budget (equipment on a mechanical plant line, say) stays like a chosen one if the line then
    moves to another WBS line."""
    if not product:
        return current
    if current and current not in (product_cost_type(product), 'preliminaries'):
        return current
    return product_cost_type(product, wbs)


class ProductCategory(models.Model):
    _inherit = 'product.category'

    jakh_cost_type = fields.Selection(COST_TYPES, string='Cost type',
                                      help='Where products of this category are reported in project budgets. Empty: the parent category\'s, '
                                           'or material for goods and subcontract for services.')
    jakh_tracking_class = fields.Selection(TRACKING_CLASSES, string='Site tracking',
                                           help='Consumable: charged to the project when issued. Tool counted by quantity: charged once when '
                                                'assigned. Returnable: lent to a project and charged by quantity and days. Tracked by serial '
                                                'number: each item lent and followed on its own. Service: not stocked. Empty: the parent category\'s.')

    jakh_is_transport = fields.Boolean(string='Haulage and transport',
                                       help='Purchases of these products move plant and materials between sites. Their cost is reported '
                                            'as transport, on the project that pays for the move. Empty: the parent category\'s.')

    def _jakh_is_transport(self):
        """Whether this category, or a parent, is haulage and transport (plan E5)."""
        category = self[:1]
        while category:
            if category.jakh_is_transport:
                return True
            category = category.parent_id
        return False

    def _jakh_cost_type(self):
        """This category's cost type, or the nearest parent's."""
        category = self[:1]
        while category:
            if category.jakh_cost_type:
                return category.jakh_cost_type
            category = category.parent_id
        return False

    def _jakh_tracking_class(self):
        """This category's site tracking, or the nearest parent's."""
        category = self[:1]
        while category:
            if category.jakh_tracking_class:
                return category.jakh_tracking_class
            category = category.parent_id
        return False


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_budget_check = fields.Selection([('block', 'Block over-budget commitments'), ('warn', 'Warn in the document history'), ('none', 'Off')],
                                         string='Budget check on purchase orders and plant bookings', default='block', required=True,
                                         help='Applies when a purchase-order line is charged to a WBS line without a requisition, '
                                              'and when plant is allocated to a WBS line at an internal rate.')
    jakh_require_wbs_on_purchases = fields.Boolean(string='Every purchase-order line needs a WBS line',
                                                   help='Confirming an order is refused while a line has no requisition and no WBS line.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_budget_check = fields.Selection(related='company_id.jakh_budget_check', readonly=False)
    jakh_require_wbs_on_purchases = fields.Boolean(related='company_id.jakh_require_wbs_on_purchases', readonly=False)


class PurchaseRequestLine(models.Model):
    _inherit = 'jakh.purchase.request.line'

    cost_type = fields.Selection(COST_TYPES, compute='_compute_cost_type', store=True, readonly=False, precompute=True,
                                 help='Where this cost is reported in the budget: material, labour, equipment, subcontract, preliminaries or other.')

    # Flagging a WBS line as preliminaries later changes the lines still being prepared; approved
    # quantities keep the cost type their commitment was recorded with.
    @api.depends('product_id', 'request_id.wbs_id.jakh_is_prelims', 'request_id.wbs_id.budget_line_ids.cost_type')
    def _compute_cost_type(self):
        for line in self:
            if line.cost_type and line.request_id.state not in ('draft', 'submitted'):
                line.cost_type = line.cost_type
            else:
                line.cost_type = line_cost_type(line.product_id, line.request_id.wbs_id, line.cost_type)


class BudgetRevision(models.Model):
    _inherit = 'jakh.project.budget.revision'

    cost_type = fields.Selection(COST_TYPES, help='Optional: the cost type this revision changes. Empty: the WBS line as a whole.')


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    jakh_wbs_id = fields.Many2one('jakh.wbs', string='WBS line', compute='_compute_jakh_wbs', store=True, readonly=False,
                                  check_company=True, index=True, domain="[('state', '=', 'released')]",
                                  help='The WBS line this cost is charged to. Lines from a requisition take the requisition’s.')
    jakh_cost_type = fields.Selection(COST_TYPES, string='Cost type', compute='_compute_jakh_cost_type', store=True, readonly=False)

    @api.depends('jakh_request_line_id')
    def _compute_jakh_wbs(self):
        for line in self:
            if line.jakh_request_line_id:
                line.jakh_wbs_id = line.jakh_request_line_id.request_id.wbs_id

    @api.depends('jakh_request_line_id.cost_type', 'product_id', 'jakh_wbs_id.jakh_is_prelims', 'jakh_wbs_id.budget_line_ids.cost_type')
    def _compute_jakh_cost_type(self):
        for line in self:
            if line.jakh_request_line_id:
                line.jakh_cost_type = line.jakh_request_line_id.cost_type
            elif line.jakh_cost_type and line.order_id.state in ('purchase', 'cancel'):
                # A confirmed order keeps the cost type its commitment was recorded with.
                line.jakh_cost_type = line.jakh_cost_type
            else:
                line.jakh_cost_type = line_cost_type(line.product_id, line.jakh_wbs_id, line.jakh_cost_type)

    def _jakh_is_direct(self):
        self.ensure_one()
        return bool(self.jakh_wbs_id and not self.jakh_request_line_id and not self.display_type
                    and not self.order_id.jakh_company_purchase)

    def _jakh_cost_target(self):
        """(project, WBS line) that this line's receipts and supplier bills are charged to: the
        requisition's, or the line's own when it was charged to a WBS line directly. Direct lines
        used to stop at their commitment, so their cost never reached the CVR (31 October 2026)."""
        self.ensure_one()
        if self.jakh_request_line_id:
            request = self.jakh_request_line_id.request_id
            return request.project_id, request.wbs_id
        if self._jakh_is_direct():
            return self.jakh_wbs_id.project_id, self.jakh_wbs_id
        return None

    def write(self, values):
        if values.get('jakh_wbs_id') and self.order_id.filtered('jakh_company_purchase'):
            raise UserError(_('A company purchase is charged to no project: its lines take no WBS line.'))
        if 'jakh_wbs_id' in values:
            Entry = self.env['jakh.project.control.entry'].sudo()
            for line in self:
                if line.jakh_wbs_id.id != values['jakh_wbs_id'] and Entry.search_count(
                        [('source_model', '=', line._name), ('source_id', '=', line.id), ('entry_type', '=', 'commitment')]):
                    raise AccessError(_('%s already has a commitment on its WBS line. Cancel the order and place it again to charge another line.', line.display_name))
        result = super().write(values)
        if set(values) & {'product_qty', 'price_unit', 'jakh_wbs_id', 'discount', 'tax_ids'}:
            self.filtered(lambda line: line.order_id.state in ('purchase', 'done'))._jakh_sync_direct_commitment()
        return result

    def _jakh_refuse_wbs_on_company_purchase(self):
        if self.filtered(lambda line: line.jakh_wbs_id and line.order_id.jakh_company_purchase):
            raise UserError(_('A company purchase is charged to no project: its lines take no WBS line.'))

    def _jakh_check_budget(self, delta):
        """Refuse or report an increase that takes the WBS line over its revised budget."""
        self.ensure_one()
        self.jakh_wbs_id._jakh_check_budget(delta, self.name or self.product_id.display_name, self.order_id,
                                            _('Revise the budget or reduce the order.'))

    def _jakh_sync_direct_commitment(self):
        """Keep each direct line's commitment equal to the untaxed value of what it still stands for while the
        order is confirmed, and zero after it is cancelled. Facts are appended, never edited."""
        Entry = self.env['jakh.project.control.entry']
        for line in self.filtered(lambda row: row._jakh_is_direct()):
            order = line.order_id
            if order.state in ('purchase', 'done') and order.currency_id != order.company_id.currency_id:
                raise UserError(_('Orders charged to a WBS line must be in company currency until an approved FX workflow is enabled.'))
            expected = line._jakh_expected_quantity() if order.state in ('purchase', 'done') else 0.0
            target = line.price_subtotal * expected / line.product_qty if line.product_qty else 0.0
            facts = Entry.sudo().search([('source_model', '=', line._name), ('source_id', '=', line.id), ('entry_type', '=', 'commitment')])
            delta = order.company_id.currency_id.round(target - sum(facts.mapped('amount')))
            if not delta:
                continue
            if delta > 0:
                line._jakh_check_budget(delta)
            Entry._record(
                name=order.name, company=order.company_id, project=line.jakh_wbs_id.project_id, wbs=line.jakh_wbs_id,
                entry_type='commitment', amount=delta, source_model=line._name, source_id=line.id,
                source_key='%s:%s:direct_commitment:%d' % (line._name, line.id, len(facts)),
                entry_date=fields.Date.context_today(self), quantity=expected - sum(facts.mapped('quantity')),
                partner=order.partner_id, notes=line.name,
            )

    def _prepare_account_move_line(self, move=False):
        values = super()._prepare_account_move_line(move=move)
        if self._jakh_is_direct():
            account = self.jakh_wbs_id.project_id.account_id
            # Stocked material is inventory until it is issued to site. The issue charges the project.
            stocked = self.product_id.is_storable and self.product_id.valuation == 'real_time'
            if account or stocked:
                values['analytic_distribution'] = False if stocked else {str(account.id): 100}
        return values


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    # The company route (1 November 2026, plan E4; critique 21): capital items, long leases and yard stock
    # bought for the company, not for one project. Its lines take no WBS line, so no project is committed;
    # a capital item reaches projects later through internal hire, yard stock when it is lent.
    jakh_company_purchase = fields.Boolean(string='Company purchase', readonly=True, copy=False,
                                           help='Capital items, long leases and yard stock bought for the company. Its lines are charged to '
                                                'no project, so no project commitment is recorded.')

    @api.model_create_multi
    def create(self, values_list):
        # A default from the caller's context counts as a value: it would be applied after this check.
        if has_server_defaults(self.env, {'jakh_company_purchase'}) or (
                not self.env.su and any(values.get('jakh_company_purchase') for values in values_list)):
            raise AccessError(_('Company purchases are raised from approved equipment and tool requests.'))
        orders = super().create(values_list)
        orders.filtered('jakh_company_purchase').order_line._jakh_refuse_wbs_on_company_purchase()
        return orders

    def write(self, values):
        if 'jakh_company_purchase' in values and not self.env.su:
            raise AccessError(_('Company purchases are raised from approved equipment and tool requests.'))
        return super().write(values)

    def button_confirm(self):
        self.filtered('jakh_company_purchase').order_line._jakh_refuse_wbs_on_company_purchase()
        for order in self:
            if order.company_id.jakh_require_wbs_on_purchases and not order.jakh_company_purchase:
                missing = order.order_line.filtered(lambda line: not line.display_type and not line.jakh_wbs_id)
                if missing:
                    raise UserError(_('Charge every line of %(order)s to a WBS line before confirming it: %(lines)s.',
                                      order=order.name, lines=', '.join(line.name or line.product_id.display_name for line in missing)))
        result = super().button_confirm()
        self.order_line._jakh_sync_direct_commitment()
        return result

    def button_cancel(self):
        result = super().button_cancel()
        self.order_line._jakh_sync_direct_commitment()
        return result


class Wbs(models.Model):
    _inherit = 'jakh.wbs'

    control_budget = fields.Monetary(string='Revised budget', compute='_compute_control', compute_sudo=True, groups='jakh_core.group_financial',
                                     help='Budget plus approved budget revisions.')
    control_committed = fields.Monetary(string='Committed', compute='_compute_control', compute_sudo=True, groups='jakh_core.group_financial',
                                        help='Approved requisitions, purchase orders and subcontract orders charged to this line.')
    control_received = fields.Monetary(string='Received', compute='_compute_control', compute_sudo=True, groups='jakh_core.group_financial',
                                       help='Goods and services received but not necessarily billed.')
    control_actual = fields.Monetary(string='Actual cost', compute='_compute_control', compute_sudo=True, groups='jakh_core.group_financial',
                                     help='Posted cost: material issued, bills, labour and plant.')
    control_forecast = fields.Monetary(string='Forecast at completion', compute='_compute_control', compute_sudo=True, groups='jakh_core.group_financial',
                                       help='The latest approved forecast; without one, the greater of the revised budget and the cost committed or incurred.')
    control_variance = fields.Monetary(string='Variance', compute='_compute_control', compute_sudo=True, groups='jakh_core.group_financial',
                                       help='Revised budget minus forecast at completion. Negative: expected overrun.')
    control_remaining = fields.Monetary(string='Remaining to commit', compute='_compute_control', compute_sudo=True, groups='jakh_core.group_financial',
                                        help='Revised budget minus committed cost.')
    control_spent_percent = fields.Float(string='% spent', compute='_compute_control', compute_sudo=True, groups='jakh_core.group_financial')
    cost_breakdown_html = fields.Html(string='By cost type', compute='_compute_control', compute_sudo=True, sanitize=False,
                                      groups='jakh_core.group_financial')

    def _jakh_boq_items(self):
        """The client's BOQ items (contract lines) on this WBS line. A preliminaries line that carries one, such as
        a priced preliminaries item, charges its costs to that item (critique 48 of the plant plan); a heading line
        of the preliminaries section carries none."""
        self.ensure_one()
        return self.env['jakh.project.contract.line'].sudo().search([('wbs_id', '=', self.id)]) if self.id else \
            self.env['jakh.project.contract.line']

    @api.model
    def _jakh_default_boq_item(self, values):
        """A request on a preliminaries line that carries exactly one BOQ item names it when it names none, so its
        cost reaches that item (review of plan M1). ``values`` are create values, filled in place."""
        if values.get('wbs_id') and not values.get('contract_line_id'):
            wbs = self.browse(values['wbs_id'])
            items = wbs._jakh_boq_items() if wbs.jakh_is_prelims else self.env['jakh.project.contract.line']
            if len(items) == 1:
                values['contract_line_id'] = items.id
        return values

    def _jakh_posting_lines(self):
        """The lines that carry this line's budget and cost: the line itself, or for a summary line the lines
        under it, at any depth, that are not summary lines themselves (critique 52 of the plant plan)."""
        self.ensure_one()
        if not self.id or not self.jakh_is_summary:
            return self
        return self.search([('id', 'child_of', self.id), ('jakh_is_summary', '=', False)])

    def _compute_control(self):
        Entry = self.env['jakh.project.control.entry'].sudo()
        # A summary line shows the totals of the lines under it.
        members = {row: row._jakh_posting_lines() for row in self}
        lines = self.browse(set().union(*(set(lines.ids) for lines in members.values()))) if members else self
        totals = {}
        for wbs, entry_type, cost_type, amount in Entry._read_group(
                [('wbs_id', 'in', lines.ids), ('entry_type', 'in', COST_FACTS + ('budget_revision',))],
                ['wbs_id', 'entry_type', 'cost_type'], ['amount:sum']):
            totals[(wbs.id, entry_type, cost_type or False)] = amount
        labels = dict(self.env['jakh.wbs.budget.line']._fields['cost_type']._description_selection(self.env))
        for row in self:
            group = members[row]
            def total(entry_type, cost_type=None):
                return sum(value for (wbs_id, kind, kind_type), value in totals.items()
                           if wbs_id in group.ids and kind == entry_type and (cost_type is None or kind_type == cost_type))
            budget = sum(group.mapped('budget_amount')) + total('budget_revision')
            committed, received, actual = total('commitment'), total('receipt'), total('actual_cost')
            eac = 0.0
            for line in group:
                forecast = Entry._latest_forecast(line) if line.id else Entry.browse()
                line_budget = line.budget_amount + sum(value for (wbs_id, kind, _type), value in totals.items()
                                                       if wbs_id == line.id and kind == 'budget_revision')
                line_total = {kind: sum(value for (wbs_id, entry_kind, _type), value in totals.items() if wbs_id == line.id and entry_kind == kind)
                              for kind in ('commitment', 'actual_cost')}
                eac += forecast.amount if forecast else max(line_budget, line_total['commitment'], line_total['actual_cost'])
            row.control_budget, row.control_committed, row.control_received, row.control_actual = budget, committed, received, actual
            row.control_forecast, row.control_variance, row.control_remaining = eac, budget - eac, budget - committed
            row.control_spent_percent = (actual / budget * 100) if budget else 0.0
            types = [key for key, _label in COST_TYPES if group.budget_line_ids.filtered(lambda line: line.cost_type == key)
                     or any(total(kind, key) for kind in COST_FACTS + ('budget_revision',))]
            rows = []
            over_budget = False
            for key in types + [False]:
                planned = (sum(group.budget_line_ids.filtered(lambda line: line.cost_type == key).mapped('amount')) if key
                           else sum(group.mapped('breakdown_difference')))
                planned += total('budget_revision', key)
                values = [planned, total('commitment', key), total('receipt', key), total('actual_cost', key)]
                if key is False and not any(values):
                    continue
                name = labels.get(key) if key else _('Not by cost type')
                rendered, exceeded = _cost_breakdown_row(name, values, row.currency_id)
                rows.append(rendered)
                over_budget = over_budget or exceeded
            header = Markup('<thead><tr><th>%s</th><th class="text-end">%s</th><th class="text-end">%s</th><th class="text-end">%s</th>'
                            '<th class="text-end">%s</th><th class="text-end">%s</th></tr></thead>') % (
                _('Cost type'), _('Budget'), _('Committed'), _('Received'), _('Actual'), _('Remaining'))
            warning = Markup('<div class="alert alert-danger" role="alert"><strong>%s</strong> %s</div>') % (
                _('Cost-type budget exceeded'),
                _('Review the highlighted cost types even when the overall forecast variance is positive.')) if over_budget else Markup('')
            row.cost_breakdown_html = (warning + Markup('<table class="table table-sm o_jakh_cost_breakdown">%s<tbody>%s</tbody></table>') % (
                header, Markup('').join(rows))) if rows else False

    def action_release_selected(self):
        """Release several draft WBS lines at once (managers). Summary lines are never released."""
        return self.filtered(lambda row: row.state == 'draft' and not row.jakh_is_summary).action_release()

    def _jakh_check_budget(self, delta, label, document, remedy, note_amounts=True):
        """Refuse or report a new commitment of ``delta`` that takes this line over its revised budget,
        as the company's budget check says (block, warn or off). Shared by purchase-order lines charged
        to a WBS line and plant bookings (31 October 2026, plan E2). A warning goes to ``document``'s
        history, without amounts when people without financial data read it (``note_amounts``);
        ``remedy`` ends the refusal, which only the person committing sees."""
        self.ensure_one()
        mode = self.company_id.jakh_budget_check
        if mode == 'none':
            return
        Entry = self.env['jakh.project.control.entry'].sudo()
        available = Entry._effective_budget(self) - Entry._sum(self, ['commitment'])
        if Decimal(str(delta)) > available:
            currency = self.company_id.currency_id
            message = _('%(line)s: %(amount)s more on %(wbs)s exceeds its remaining budget of %(available)s.',
                        line=label, amount=currency.format(delta), wbs=self.display_name, available=currency.format(float(available)))
            if mode == 'block':
                raise BudgetExceeded(message + ' ' + remedy)
            document.message_post(body=message if note_amounts else _('%(line)s takes %(wbs)s over its remaining budget.',
                                                                      line=label, wbs=self.display_name))


class ContractLine(models.Model):
    _inherit = 'jakh.project.contract.line'

    boq_committed = fields.Monetary(string='Committed', compute='_compute_boq_control', compute_sudo=True, groups='jakh_core.group_financial',
                                    currency_field='currency_id', help='Commitments charged to this BOQ item.')
    boq_actual = fields.Monetary(string='Actual cost', compute='_compute_boq_control', compute_sudo=True, groups='jakh_core.group_financial',
                                 currency_field='currency_id', help='Posted cost charged to this BOQ item.')
    boq_budget = fields.Monetary(string='Revised budget', compute='_compute_boq_control', compute_sudo=True, groups='jakh_core.group_financial',
                                 currency_field='currency_id', help='Revised budget of the WBS line behind this BOQ item.')

    def _compute_boq_control(self):
        Entry = self.env['jakh.project.control.entry'].sudo()
        totals = {(line.id, kind): amount for line, kind, amount in Entry._read_group(
            [('contract_line_id', 'in', self.ids), ('entry_type', 'in', ('commitment', 'actual_cost'))],
            ['contract_line_id', 'entry_type'], ['amount:sum'])}
        for line in self:
            line.boq_committed = totals.get((line.id, 'commitment'), 0.0)
            line.boq_actual = totals.get((line.id, 'actual_cost'), 0.0)
            line.boq_budget = line.wbs_id.sudo().control_budget if line.wbs_id else 0.0
