"""Cost that made nothing: repairs, and production that was reversed.

IAS 2 keeps abnormal material, labour and overhead out of inventory. The unit keeps the value it had. What was
spent on it stays in work in progress until Finance says who bears it, and Finance posts it once.
"""
from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL
from odoo.addons.jakh_operations.models.material_workflow import _MATERIAL_POST
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import authorise, require_fabrication

MONEY = 'jakh_core.group_finance,jakh_core.group_auditor'
CHARGES = [('project', 'Project'), ('company', 'Company')]
# Workshop causes are the company's own. Design, client and test causes belong to the project's scope.
COMPANY_CAUSES = {'material', 'workmanship', 'cutting', 'machine', 'handling', 'recall', 'subcontract'}


def usual_charge(cause):
    """A hint for Finance, not a decision."""
    return False if cause in (False, 'other') else 'company' if cause in COMPANY_CAUSES else 'project'


def losses():
    """Every loss, with the cost it should carry now, the part of it in the journals, and what was charged."""
    return SQL("""
        SELECT loss.id, loss.release_id, loss.move_id, loss.charge, loss.state, project.account_id,
               COALESCE(labour.amount, 0) + COALESCE(spent.stock, 0) AS stock,
               COALESCE(labour.amount, 0) + COALESCE(spent.journal, 0) AS ledger,
               COALESCE(posted.amount, 0) + COALESCE(fixed.amount, 0) AS journal,
               COALESCE(fact.amount, 0) AS project, COALESCE(analytic.amount, 0) AS analytic
          FROM jakh_fabrication_loss loss
          JOIN jakh_fabrication_release batch ON batch.id = loss.release_id
          JOIN jakh_fabrication_demand demand ON demand.id = batch.demand_id
          JOIN project_project project ON project.id = demand.project_id
          LEFT JOIN LATERAL (
            SELECT SUM(line.debit) AS amount FROM account_move_line line
             WHERE loss.unbuild_id IS NULL AND line.parent_state = 'posted' AND line.move_id IN (
                SELECT cost.move_id FROM mrp_workorder work
                  JOIN mrp_workcenter_productivity time ON time.workorder_id = work.id
                  JOIN account_move_line cost ON cost.id = time.account_move_line_id
                 WHERE work.production_id = loss.production_id)) labour ON TRUE
          LEFT JOIN LATERAL (
            SELECT SUM(part.sign * CASE WHEN m.is_out THEN -m.value ELSE m.value END) AS stock,
                   SUM(part.sign * (COALESCE(own.amount, 0) + COALESCE(change.amount, 0))) AS journal
              FROM (
                SELECT id, 1 AS sign FROM stock_move WHERE loss.unbuild_id IS NULL AND raw_material_production_id = loss.production_id
                UNION ALL SELECT id, -1 FROM stock_move WHERE loss.unbuild_id IS NULL AND production_id = loss.production_id
                UNION ALL SELECT gone.id, CASE WHEN back.production_id IS NULL THEN -1 ELSE 1 END
                  FROM stock_move gone JOIN stock_move back ON back.id = gone.origin_returned_move_id
                 WHERE gone.unbuild_id = loss.unbuild_id) part
              JOIN stock_move m ON m.id = part.id AND m.state = 'done' AND m.is_scrap IS NOT TRUE
              LEFT JOIN LATERAL (
                SELECT SUM(line.debit) AS amount FROM account_move_line line
                 WHERE line.stock_move_id = m.id AND line.move_id = m.account_move_id AND line.parent_state = 'posted') own ON TRUE
              LEFT JOIN LATERAL (
                SELECT SUM(line.balance) AS amount FROM jakh_fabrication_adjustment_line fix
                  JOIN account_move_line line ON line.id = fix.line_id AND line.parent_state = 'posted'
                 WHERE fix.move_id = m.id AND fix.loss_id IS NULL) change ON TRUE) spent ON TRUE
          LEFT JOIN LATERAL (
            SELECT SUM(line.balance) AS amount FROM account_move_line line
             WHERE line.move_id = loss.journal_id AND line.account_id = loss.account_id AND line.parent_state = 'posted') posted ON TRUE
          LEFT JOIN LATERAL (
            SELECT SUM(line.balance) AS amount FROM jakh_fabrication_adjustment_line fix
              JOIN account_move_line line ON line.id = fix.line_id AND line.parent_state = 'posted'
             WHERE fix.loss_id = loss.id) fixed ON TRUE
          LEFT JOIN LATERAL (
            SELECT SUM(entry.amount) AS amount FROM jakh_project_control_entry entry
             WHERE entry.source_id = loss.id AND entry.source_model = 'jakh.fabrication.loss'
               AND entry.entry_type = 'actual_cost') fact ON TRUE
          LEFT JOIN LATERAL (
            SELECT -SUM(charge.amount) AS amount FROM account_analytic_line charge
             WHERE charge.account_id = project.account_id AND charge.move_line_id IN (
                SELECT line.id FROM account_move_line line WHERE line.move_id = loss.journal_id
                UNION ALL SELECT fix.line_id FROM jakh_fabrication_adjustment_line fix WHERE fix.loss_id = loss.id)) analytic ON TRUE
    """)


def check_posting_date(company, date, journal):
    """An open accounting date, today or earlier, that no stock closing covers."""
    env = company.env
    if date > fields.Date.context_today(company):
        raise UserError(env._('Choose today or an earlier accounting date.'))
    if company._get_violated_lock_dates(date, False, journal):
        raise UserError(env._('%s is in a locked period. Choose an open date, or ask an accounting administrator to reopen it.',
                              fields.Date.to_string(date)))
    closed = fields.Date.to_date(company._get_last_closing_date())
    if closed and date < closed:
        raise UserError(env._('Stock was closed on %s. Choose that day or a later one.', fields.Date.to_string(closed)))


class Company(models.Model):
    _inherit = 'res.company'

    fabrication_rework_cost = fields.Selection(
        [('expense', 'Charge it as a loss'), ('keep', 'Add it to the value of the unit')], default='expense', required=True,
        string='Cost of rework', help='IAS 2 keeps abnormal cost out of stock. Applies to rework orders approved from now on.')
    fabrication_solo_limit = fields.Monetary(
        string='Correction one person may post', help='Above this amount, one finance user prepares a cost correction and another posts it.')

    _fabrication_limit = models.Constraint('CHECK(fabrication_solo_limit >= 0)', 'Enter zero or a positive amount.')


class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    fabrication_rework_cost = fields.Selection(related='company_id.fabrication_rework_cost', readonly=False)
    fabrication_solo_limit = fields.Monetary(related='company_id.fabrication_solo_limit', readonly=False,
                                             currency_field='company_currency_id')


class Charged(models.AbstractModel):
    """A record of a batch whose cost can reach the project."""
    _name = 'jakh.fabrication.charged'
    _description = 'Fabrication cost charged to a project'

    def _charge_loss(self, expense, key, quantity, source, cost_type='material'):
        """The project's cost, tied to its posted journal item."""
        demand = self.release_id.demand_id
        line = demand.contract_line_id if not self.release_id.extra_demand_ids else demand.contract_line_id.browse()
        entry = self.env['jakh.project.control.entry']._record(
            name=getattr(source, 'reference', False) or self.display_name, company=self.company_id, project=self.project_id,
            wbs=demand.wbs_id, entry_type='actual_cost', amount=expense.balance, quantity=quantity,
            source_model=source._name, source_id=source.id, source_key=key,
            entry_date=expense.move_id.date, contract=line.contract_id, contract_line=line,
            cost_type=cost_type, cost_source='loss')
        entry._attach_posting(expense)
        return entry


class Loss(models.Model):
    _name = 'jakh.fabrication.loss'
    _inherit = ['mail.thread', 'jakh.fabrication.charged']
    _description = 'Fabrication loss'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.demand_id.project_id', store=True, string='Project')
    currency_id = fields.Many2one(related='company_id.currency_id')
    rework_id = fields.Many2one('jakh.fabrication.rework', readonly=True, ondelete='restrict', index='btree_not_null',
                                string='Rework')
    reversal_id = fields.Many2one('jakh.fabrication.reversal', readonly=True, ondelete='restrict', index='btree_not_null',
                                  string='Reversal')
    production_id = fields.Many2one('mrp.production', required=True, readonly=True, check_company=True, ondelete='restrict',
                                    string='Production order')
    unbuild_id = fields.Many2one('mrp.unbuild', readonly=True, ondelete='restrict', string='Disassembly order')
    move_id = fields.Many2one('stock.move', required=True, readonly=True, ondelete='restrict', string='Stock movement')
    reason = fields.Char(compute='_reason', compute_sudo=True, string='Why')
    date = fields.Date(required=True, default=fields.Date.context_today, tracking=True, string='Accounting date')
    charge = fields.Selection(CHARGES, tracking=True, string='Cost borne by')
    usual = fields.Selection(CHARGES, compute='_reason', compute_sudo=True, string='Usually borne by')
    note = fields.Char(tracking=True, string='Decision note')
    state = fields.Selection([('open', 'Waiting for Finance'), ('posted', 'Posted')], default='open', required=True,
                             readonly=True, tracking=True, string='Stage')
    amount = fields.Monetary(compute='_amount', compute_sudo=True, string='Amount')
    posted_amount = fields.Monetary(readonly=True, copy=False, string='Posted amount')
    account_id = fields.Many2one('account.account', readonly=True, copy=False, ondelete='restrict', string='Loss account')
    journal_id = fields.Many2one('account.move', readonly=True, copy=False, check_company=True, ondelete='restrict',
                                 index='btree_not_null', string='Journal entry')
    entry_id = fields.Many2one('jakh.project.control.entry', readonly=True, copy=False, check_company=True,
                               ondelete='restrict', string='Project cost entry')
    posted_by = fields.Many2one('res.users', readonly=True, copy=False, string='Posted by')
    posted_on = fields.Datetime(readonly=True, copy=False, string='Posted on')

    @api.depends('rework_id', 'reversal_id')
    def _compute_display_name(self):
        for row in self:
            source = row.rework_id or row.reversal_id
            row.display_name = _('Loss: %s', source.display_name or '')

    @api.depends('rework_id', 'reversal_id')
    def _reason(self):
        for row in self:
            row.reason = row.rework_id.defect or row.reversal_id.note
            row.usual = usual_charge(row.rework_id.cause or row.reversal_id.cause)

    @api.depends('state', 'posted_amount')
    def _amount(self):
        found = self._facts() if self.ids else {}
        for row in self:
            row.amount = row.posted_amount if row.state == 'posted' else row.currency_id.round(found.get(row.id, (0, 0))[1])

    def _facts(self):
        """{loss: (cost it should carry, part of it still in the journals of work in progress)}"""
        self.env.flush_all()
        self.env.cr.execute(SQL('SELECT id, stock, ledger FROM (%s) loss WHERE id = ANY(%s)', losses(), self.ids))
        return {key: (float(stock), float(ledger)) for key, stock, ledger in self.env.cr.fetchall()}

    def _open(self, vals):
        """Kept only when something was spent."""
        row = super().create(vals)
        if row.currency_id.is_zero(row._facts()[row.id][0]):
            super(Loss, row).unlink()
            return self.browse()
        return row

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Losses follow the workshop records.'))

    def unlink(self):
        raise AccessError(_('Losses follow the workshop records.'))

    def write(self, vals):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_finance'])
        lock_records(self, touch=True)
        if set(vals) - {'charge', 'note', 'date'} or any(row.state != 'open' for row in self):
            raise AccessError(_('Losses follow the workshop records.'))
        return super().write(vals)

    def _set(self, vals):
        return super().write(vals)

    def _involved(self):
        """People who asked for the work or approved it. None of them says who pays for it."""
        rework, reversal = self.rework_id, self.reversal_id
        return rework.create_uid | rework.decided_by | reversal.create_uid

    def action_post(self):
        self = authorise(self, ['group_finance'])  # noqa: PLW0642
        lock_records(self.release_id, touch=True)
        lock_records(self, touch=True)
        if self.state == 'posted':
            return True
        if self.env.user in self._involved():
            raise AccessError(_('A different person must decide who bears this cost.'))
        if not self.charge:
            raise UserError(_('Choose who bears the cost.'))
        if self.charge != self.usual and self.usual and not (self.note or '').strip():
            raise UserError(_('Record why this cost is not borne as usual.'))
        self.project_id._jakh_assert_open()
        company, order = self.company_id, self.production_id
        journal = company.account_stock_journal_id
        check_posting_date(company, self.date, journal)
        account = company.scrap_location_id.valuation_account_id
        process = order.production_location_id.valuation_account_id
        amount = company.currency_id.round(self._facts()[self.id][1])
        if company.currency_id.is_zero(amount):
            raise UserError(_('No cost of this work is left in work in progress.'))
        if not account or not process or account == process or account.account_type not in ('expense', 'expense_direct_cost'):
            raise UserError(_('Set an expense account on the scrap location before posting this cost.'))
        project = self.project_id.account_id if self.charge == 'project' else self.env['account.analytic.account']
        entry = self.env['account.move'].with_company(company).with_context(_jakh_material_posting=_MATERIAL_POST).create(dict(
            move_type='entry', journal_id=journal.id, date=self.date, ref=self.display_name, line_ids=[Command.create(dict(
                account_id=side.id, name=self.display_name, balance=balance, stock_move_id=self.move_id.id,
                product_id=order.product_id.id,
                analytic_distribution={str(project.id): 100} if project and side == account else False))
                for side, balance in ((account, amount), (process, -amount))]))
        entry._post()
        if entry.state != 'posted' or entry.date != self.date:
            raise UserError(_('%s is in a locked period. Choose an open date, or ask an accounting administrator to reopen it.',
                              fields.Date.to_string(self.date)))
        fact = self.env['jakh.project.control.entry']
        if self.charge == 'project':
            fact = self._charge_loss(entry.line_ids.filtered(lambda line: line.account_id == account),
                                     'fabrication.loss:%s' % self.id, 0, self, cost_type='other')
        super().write(dict(state='posted', posted_amount=amount, account_id=account.id, journal_id=entry.id, entry_id=fact.id,
                           posted_by=self.env.uid, posted_on=fields.Datetime.now()))
        self.env.invalidate_all()
        return True

    def action_open_batch(self):
        self.ensure_one()
        return form_action(self.release_id)


class LossRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    losses = fields.One2many('jakh.fabrication.loss', 'release_id', readonly=True, groups=MONEY, string='Repair and reversal losses')
    loss_cost = fields.Monetary(compute='_loss_cost', compute_sudo=True, groups=MONEY, string='Posted losses')
    open_losses = fields.Integer(compute='_loss_cost', compute_sudo=True, groups=MONEY, string='Losses waiting for Finance')

    @api.depends('losses.state', 'losses.posted_amount')
    def _loss_cost(self):
        for row in self:
            posted = row.losses.filtered(lambda loss: loss.state == 'posted')
            row.loss_cost, row.open_losses = sum(posted.mapped('posted_amount')), len(row.losses - posted)

    def action_losses(self):
        batch = authorise(self, ['group_finance', 'group_auditor'], 'read')
        waiting = batch.losses.filtered(lambda loss: loss.state == 'open')
        if len(waiting) == 1:
            return form_action(self.env[waiting._name].browse(waiting.id))
        return dict(type='ir.actions.act_window', name=_('Repair and reversal losses'), res_model='jakh.fabrication.loss',
                    view_mode='list,form', domain=[('release_id', '=', self.id)])


class LossOrder(models.Model):
    _inherit = 'mrp.production'

    fabrication_loss = fields.Boolean(readonly=True, copy=False, string='Added cost is a loss')

    def _unit_value(self):
        """What the held units were worth when this repair took them in."""
        units = self.move_raw_ids.filtered(lambda move: move.state == 'done' and move.product_id == self.product_id)
        return abs(sum(units.mapped('value')))

    def _cal_price(self, consumed_moves):
        result = super()._cal_price(consumed_moves)
        for order in self.filtered('fabrication_loss'):
            finished = order.move_finished_ids.filtered(
                lambda move: move.product_id == order.product_id and move.state not in ('done', 'cancel') and move.quantity)
            if finished:
                finished.price_unit = order._unit_value() / sum(
                    move.uom_id._compute_quantity(move.quantity, move.product_id.uom_id) for move in finished)
        return result

    def _post_inventory(self, cancel_backorder=False):
        result = super()._post_inventory(cancel_backorder=cancel_backorder)
        for order in self.sudo().filtered(lambda row: row.fabrication_loss and row.state == 'done'):
            if not self.env['jakh.fabrication.loss'].sudo().search_count([('production_id', '=', order.id)], limit=1):
                self.env['jakh.fabrication.loss'].sudo()._open(dict(
                    release_id=order.fabrication_rework_id.release_id.id, rework_id=order.fabrication_rework_id.id,
                    production_id=order.id, move_id=order._fabrication_output().move_id[:1].id))
        return result


class LossMove(models.Model):
    _inherit = 'stock.move'

    def _get_value_from_production(self, quantity):
        order = self.production_id
        if not order.fabrication_loss or self.product_id != order.product_id:
            return super()._get_value_from_production(quantity)
        made = sum(move._get_valued_qty() for move in order.move_finished_ids if move.state == 'done')
        value = order._unit_value() * quantity / made if made else 0
        return dict(value=value, quantity=quantity, description=_('The value these units had before their repair'))
