"""Bring the journals and the project's cost up to the current stock value.

A supplier's bill, a credit, an exchange rate or a landed cost can change what a component cost after it was
built in or delivered. Odoo then revalues the stock movements and leaves their journals alone. Finance
decides when to post the difference. The amounts come from the records: nobody types them.
"""
from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL
from odoo.addons.jakh_operations.models.material_workflow import _MATERIAL_POST
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import authorise, require_fabrication
from .cost import KINDS, MONEY, movements
from .loss import check_posting_date, losses

_CHARGED = ('site', 'scrap_project', 'loss_project')


class Adjustment(models.Model):
    _name = 'jakh.fabrication.adjustment'
    _inherit = ['mail.thread']
    _description = 'Fabrication cost correction'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, check_company=True, ondelete='restrict',
                                 index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.demand_id.project_id', store=True, string='Project')
    currency_id = fields.Many2one(related='company_id.currency_id')
    date = fields.Date(required=True, default=fields.Date.context_today, tracking=True, string='Accounting date')
    reason = fields.Char(required=True, tracking=True, string='Reason')
    state = fields.Selection([('draft', 'Draft'), ('posted', 'Posted')], default='draft', readonly=True, required=True,
                             tracking=True, string='Stage')
    check_ids = fields.Many2many('jakh.fabrication.cost', compute='_check', compute_sudo=True, string='Cost check')
    line_ids = fields.One2many('jakh.fabrication.adjustment.line', 'adjustment_id', readonly=True, string='Corrected movements')
    project_cost = fields.Monetary(readonly=True, copy=False, string='Added to project cost')
    move_id = fields.Many2one('account.move', readonly=True, copy=False, check_company=True, ondelete='restrict',
                              string='Journal entry')
    posted_by = fields.Many2one('res.users', readonly=True, copy=False, string='Posted by')
    posted_on = fields.Datetime(readonly=True, copy=False, string='Posted on')

    @api.depends('release_id', 'date')
    def _compute_display_name(self):
        for row in self:
            row.display_name = _('Cost correction of %s', row.release_id.display_name or '')

    @api.depends('release_id', 'state')
    def _check(self):
        for row in self:
            row.check_ids = row.release_id.cost_ids

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        allowed = {'release_id', 'date', 'reason'}
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + name in self.env.context for name in set(self._fields) - allowed):
                raise AccessError(_('Cost corrections are controlled by workflow.'))
            batch = self.env['jakh.fabrication.release'].browse(
                vals.get('release_id') or self.env.context.get('default_release_id')).exists()
            batch = authorise(batch, ['group_finance'], 'read')
            if batch.company_id != self.env.company:
                raise UserError(_('Switch to the company of this batch first.'))
        return super().create(vals_list)

    def write(self, vals):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_finance'])
        lock_records(self, touch=True)
        if set(vals) - {'date', 'reason'} or any(row.state != 'draft' for row in self):
            raise AccessError(_('Cost corrections are controlled by workflow.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _keep_posted(self):
        if any(row.state != 'draft' for row in self):
            raise AccessError(_('Cost corrections are controlled by workflow.'))

    def _differences(self):
        """[(kind, side, movement, amount, loss)] for each movement or loss whose journal differs from its cost now."""
        self.env.flush_all()
        self.env.cr.execute(SQL("""
            SELECT kind, side, move_id, stock - journal, NULL AS loss FROM (%s) entry
             WHERE release_id = %s AND missing = 0 AND ABS(stock - journal) >= 0.005
            UNION ALL
            SELECT CASE WHEN charge = 'project' THEN 9 ELSE 10 END, 1, move_id, stock - journal, id FROM (%s) lost
             WHERE release_id = %s AND state = 'posted' AND ABS(stock - journal) >= 0.005
             ORDER BY 1, 3
        """, movements(), self.release_id.id, losses(), self.release_id.id))
        return [(KINDS[kind - 1][0], side, self.env['stock.move'].browse(move), self.currency_id.round(float(amount)),
                 self.env['jakh.fabrication.loss'].browse(loss)) for kind, side, move, amount, loss in self.env.cr.fetchall()]

    def _accounts(self, move, loss):
        """(debit, credit) of the movement's own journal. Settings changed since then do not matter."""
        if loss:
            return loss.account_id, loss.journal_id.line_ids.account_id - loss.account_id
        lines = move.account_move_id.line_ids.filtered(lambda line: line.stock_move_id == move)
        debit, credit = lines.filtered(lambda line: line.balance > 0), lines.filtered(lambda line: line.balance < 0)
        if not debit or not credit:  # It was worth nothing when it was posted.
            values = move._get_account_move_line_vals()
            return tuple(self.env['account.account'].browse(
                next(line['account_id'] for line in values if bool(line[side]))) for side in ('debit', 'credit'))
        return debit.account_id, credit.account_id

    def action_post(self):
        self = authorise(self, ['group_finance'])  # noqa: PLW0642
        batch = self.release_id
        lock_records(batch, touch=True)
        lock_records(self, touch=True)
        if self.state != 'draft':
            raise UserError(_('This correction is already posted.'))
        if not (self.reason or '').strip():
            raise UserError(_('Record why the cost changed.'))
        self.project_id._jakh_assert_open()
        journal = self.company_id.account_stock_journal_id
        check_posting_date(self.company_id, self.date, journal)
        found = self._differences()
        if not found:
            raise UserError(_('Stock value and journals already agree. There is nothing to correct.'))
        limit = self.company_id.fabrication_solo_limit
        if self.env.user == self.create_uid and self.currency_id.compare_amounts(max(abs(row[3]) for row in found), limit) > 0:
            raise AccessError(_('A different finance user must post this correction.'))
        latest = max((loss.journal_id or move.account_move_id).date for _kind, _side, move, _amount, loss in found)
        if self.date < latest:
            raise UserError(_('Choose %s or a later date. The correction cannot come before the journals it corrects.',
                              fields.Date.to_string(latest)))
        project = self.project_id.account_id
        lines, plan = [], []
        for kind, side, move, amount, loss in found:
            debit, credit = self._accounts(move, loss)
            charge = kind in _CHARGED and (debit if side > 0 else credit)
            for account, balance in ((debit, amount), (credit, -amount)):
                lines.append(Command.create(dict(
                    account_id=account.id, name='%s - %s' % (move.reference or self.display_name, move.product_id.name),
                    balance=balance, product_id=move.product_id.id, stock_move_id=move.id,
                    analytic_distribution={str(project.id): 100} if project and account == charge else False)))
            plan.append((kind, side, move, amount, debit, charge, loss))
        entry = self.env['account.move'].with_company(self.company_id).with_context(_jakh_material_posting=_MATERIAL_POST).create(dict(
            move_type='entry', journal_id=journal.id, date=self.date, ref=self.display_name, line_ids=lines))
        entry._post()
        if entry.state != 'posted' or entry.date != self.date:
            raise UserError(_('%s is in a locked period. Choose an open date, or ask an accounting administrator to reopen it.',
                              fields.Date.to_string(self.date)))
        rows, charged = [], 0
        for kind, side, move, amount, debit, charge, loss in plan:
            own = entry.line_ids.filtered(lambda line, move=move: line.stock_move_id == move)
            line = own.filtered(lambda line: line.account_id == debit and self.currency_id.compare_amounts(line.balance, amount) == 0)
            fact = self._charge(loss or move, own.filtered(
                lambda line: line.account_id == charge and self.currency_id.compare_amounts(line.balance, side * amount) == 0)) if charge else False
            rows.append(dict(adjustment_id=self.id, kind=kind, move_id=move.id, loss_id=loss.id, amount=side * amount, line_id=line.id,
                             entry_id=fact.id if fact else False))
            charged += side * amount if charge else 0
            if loss:
                loss._set(dict(posted_amount=loss.posted_amount + amount))
            for scrap in self.release_id.scraps.filtered(lambda row, move=move: row.move_id == move):
                scrap._set(dict(cost=scrap.cost + amount))
        self.env['jakh.fabrication.adjustment.line']._append(rows)
        super(Adjustment, self).write(dict(state='posted', move_id=entry.id, project_cost=charged, posted_by=self.env.uid,
                                          posted_on=fields.Datetime.now(), reason=self.reason.strip()))
        self.env.invalidate_all()
        return True

    def _charge(self, source, expense):
        """The project's share, on the same work package, contract line and cost type as the original."""
        key = '%s:%s:fabrication_correction:%s' % (source._name, source.id, self.id)
        entries = self.env['jakh.project.control.entry']
        first = entries.search([('source_model', '=', source._name), ('source_id', '=', source.id),
                                ('entry_type', '=', 'actual_cost')], order='id', limit=1)
        if first:
            fact = entries._record(
                name=self.display_name, company=self.company_id, project=self.project_id, wbs=first.wbs_id,
                entry_type='actual_cost', amount=expense.balance, source_model=source._name, source_id=source.id, source_key=key,
                entry_date=expense.move_id.date, contract=first.contract_id, contract_line=first.contract_line_id,
                location=first.location_id, discipline=first.discipline_id, reverses=first.source_key, notes=self.reason)
            fact._attach_posting(expense)
            return fact
        # It was worth nothing when it was posted, so it has no entry yet.
        scrap = self.release_id.scraps.filtered(lambda row: row.move_id == source)
        return scrap._charge_loss(expense, key, 0, source)

    def action_open_batch(self):
        self.ensure_one()
        return form_action(self.release_id)


class AdjustmentLine(models.Model):
    _name = 'jakh.fabrication.adjustment.line'
    _description = 'Corrected fabrication movement'
    _order = 'id'
    _check_company_auto = True

    adjustment_id = fields.Many2one('jakh.fabrication.adjustment', required=True, readonly=True, ondelete='cascade',
                                    index=True, string='Cost correction')
    company_id = fields.Many2one(related='adjustment_id.company_id', store=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    kind = fields.Selection(KINDS, required=True, readonly=True, string='Cost')
    move_id = fields.Many2one('stock.move', required=True, readonly=True, ondelete='restrict', index=True, string='Stock movement')
    loss_id = fields.Many2one('jakh.fabrication.loss', readonly=True, ondelete='restrict', index='btree_not_null', string='Loss')
    product_id = fields.Many2one(related='move_id.product_id', string='Product')
    amount = fields.Monetary(readonly=True, string='Change in cost')
    line_id = fields.Many2one('account.move.line', required=True, readonly=True, ondelete='restrict', string='Journal item')
    entry_id = fields.Many2one('jakh.project.control.entry', readonly=True, ondelete='restrict', string='Project cost entry')

    def _append(self, rows):
        return super().create(rows)

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Cost corrections are controlled by workflow.'))

    def write(self, vals):
        raise AccessError(_('Cost corrections are controlled by workflow.'))

    @api.ondelete(at_uninstall=False)
    def _keep(self):
        raise AccessError(_('Cost corrections are controlled by workflow.'))


class CorrectedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    adjustment_ids = fields.One2many('jakh.fabrication.adjustment', 'release_id', readonly=True, groups=MONEY,
                                     string='Cost corrections')

    def action_correct_cost(self):
        batch = authorise(self, ['group_finance'], 'read')
        waiting = batch.adjustment_ids.filtered(lambda row: row.state == 'draft')[:1]
        if waiting:
            return form_action(self.env[waiting._name].browse(waiting.id))
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.adjustment', view_mode='form',
                    name=_('Correct posted cost'), context=dict(default_release_id=self.id))
