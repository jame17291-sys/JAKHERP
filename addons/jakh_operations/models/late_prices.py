"""Supplier prices that arrive after the goods were used (29 December 2026).

Goods are valued at the order price until the supplier bills them. When some were used before that, the new price
belongs to them as well. Odoo recalculates the value of every stock movement, but leaves the journals as they are and
does not know the project. Here the difference is posted with the document that caused it: one new pair of journal
items on the accounts of the original movement, and one new cost entry on the same work package. Nothing that was
posted before is changed.

Only a supplier's bill, credit or debit note, a change of the order, and a landed cost do this. Every other edit of a
posted issue is still refused.
"""
from collections import defaultdict

from odoo import Command, api, fields, models, _

from .material_workflow import _MATERIAL_POST
from .procurement import lock_records


class _Repricing:
    """The values from before a supplier's document. Made by the server: a request cannot send one in its context."""

    def __init__(self):
        self.before, self.active = {}, True


def _repricing(env):
    token = env.context.get('_jakh_repricing')
    return token if isinstance(token, _Repricing) and token.active else None


def reprice(records, action, documents, date):
    """Run ``action`` on ``records``, then post what it changed in the cost of goods already used.

    ``documents`` get a note about it. ``date`` is called after the action, when the accounting date is final."""
    if _repricing(records.env):
        return action(records)
    token = _Repricing()
    result = action(records.with_context(_jakh_repricing=token))
    token.active = False
    if token.before:
        records.env['stock.move']._jakh_post_price_changes(token.before, documents, date())
    return result.with_env(records.env) if isinstance(result, models.BaseModel) else result


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _jakh_goods_bills(self):
        return self.filtered(lambda move: move.move_type in ('in_invoice', 'in_refund') and move.invoice_line_ids.purchase_line_id)

    def _jakh_reprice(self, action):
        bills = self._jakh_goods_bills()
        return reprice(self, action, bills, lambda: max(bills.mapped('date'))) if bills else action(self)

    def _post(self, soft=True):
        return self._jakh_reprice(lambda moves: super(AccountMove, moves)._post(soft=soft))

    def button_draft(self):
        return self._jakh_reprice(lambda moves: super(AccountMove, moves).button_draft())

    def button_cancel(self):
        return self._jakh_reprice(lambda moves: super(AccountMove, moves).button_cancel())


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    def write(self, values):
        if not {'price_unit', 'product_qty', 'uom_id'} & set(values) or not self.sudo().move_ids.filtered(lambda move: move.state == 'done'):
            return super().write(values)
        for order, lines in self.grouped('order_id').items():
            reprice(lines, lambda rows: super(PurchaseOrderLine, rows).write(values), order,
                    lambda: fields.Date.context_today(self))
        return True

    @api.depends('invoice_lines.price_subtotal', 'invoice_lines.move_id.debit_origin_id')
    def _compute_qty_invoiced(self):
        super()._compute_qty_invoiced()

    def _prepare_qty_invoiced(self):
        """A credit or an extra charge for the price alone leaves the billed quantity as it is."""
        billed = super()._prepare_qty_invoiced()
        for line in self:
            for note in line._jakh_price_only(line._get_invoice_lines().filtered(lambda item: item.parent_state != 'cancel')):
                quantity = note.product_uom_id._compute_quantity(note.quantity, line.uom_id)
                billed[line] += quantity if note.move_type == 'in_refund' else -quantity
        return billed

    def _jakh_price_only(self, lines):
        """The supplier's credit and debit notes among ``lines`` that change the price and move no goods.

        Such a note repeats the quantity of its bill at the difference in price. Counted as goods, a credit would make
        them look unbilled and a debit note would bill them twice."""
        self.ensure_one()
        notes = lines.filtered(lambda line: line.quantity > 0 and (line.move_type == 'in_refund' or line.move_id.debit_origin_id))
        if not notes or self.product_id.type == 'service':
            return self.env['account.move.line']
        unit = self.product_id.uom_id
        currency = self.company_id.currency_id

        def quantity(line):
            return line.product_uom_id._compute_quantity(line.quantity, unit, round=False)

        def value(line):
            return line.price_subtotal / (line.currency_rate or 1)
        bills = lines.filtered(lambda line: line.quantity > 0 and line.move_type == 'in_invoice') - notes
        lowest = min((value(line) / quantity(line) for line in bills), default=0)
        lower = notes.filtered(lambda line: currency.compare_amounts(lowest * quantity(line) - value(line), currency.rounding) > 0)
        done = self.sudo().move_ids.filtered(lambda move: move.state == 'done')
        found = self.env['account.move.line']
        # Goods that really went back count as goods, whatever the supplier pays for them.
        returned = sum(move._get_valued_qty() for move in done if move.is_out)
        for note in notes.filtered(lambda line: line.move_type == 'in_refund').sorted(lambda line: (line in lower, line.id)):
            returned -= quantity(note)
            if note in lower and unit.compare(returned, 0) < 0:
                found |= note
        # A debit note bills goods only while some of those received are not billed yet.
        unbilled = sum(move._get_valued_qty() for move in done if move.is_in) - sum(map(quantity, bills))
        for note in notes.filtered(lambda line: line.move_type == 'in_invoice').sorted('id'):
            if note in lower or unit.compare(quantity(note), unbilled) > 0:
                found |= note
            else:
                unbilled -= quantity(note)
        return found


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _get_quantity_from_bill(self, aml, quantity):
        posted = self.purchase_line_id.invoice_lines.filtered(lambda line: line.parent_state == 'posted')
        return 0 if aml in self.purchase_line_id._jakh_price_only(posted) else super()._get_quantity_from_bill(aml, quantity)

    def _get_value_from_quotation(self, quantity):
        """Goods sent back to the supplier are never billed. Once all the others are, they take the billed price too:
        at the order price they would leave part of the difference with the goods that stayed."""
        data = super()._get_value_from_quotation(quantity)
        line, unit = self.purchase_line_id, self.product_id.uom_id
        done = line.move_ids.filtered(lambda move: move.state == 'done' and move.product_id == self.product_id)
        returned = sum(move._get_valued_qty() for move in done if move.is_out)
        if unit.is_zero(returned) or not data.get('quantity'):
            return data
        billed = value = 0
        for item in line.invoice_lines.filtered(lambda row: row.parent_state == 'posted'):
            sign = {'in_invoice': 1, 'in_refund': -1}.get(item.move_type, 0)
            billed += sign * self._get_quantity_from_bill(item, quantity)
            value += sign * self._get_value_from_bill(item)
        kept = sum(move._get_valued_qty() for move in done if move.is_in or move.is_dropship) - returned
        if unit.compare(billed, 0) <= 0 or unit.compare(kept, billed) > 0:
            return data
        value = data['quantity'] * value / billed
        return {**data, 'value': value, 'description': _(
            '%(value)s for %(quantity)s %(unit)s sent back to the supplier, at the billed price',
            value=self.company_currency_id.format(value), quantity=data['quantity'], unit=unit.name)}

    def _action_done(self, cancel_backorder=False):
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        # A bill posted at the same moment recalculates the goods used until now. One of the two has to see the other.
        used = moves.sudo().filtered(lambda move: move.is_out and move.account_move_id).product_id
        lock_records(used, touch=True)
        return moves

    def _set_value(self, recompute_date=None, skip_check=False):
        """Recalculate what the document changed: the receipt, the goods used since then, and what came back of them.

        Odoo stops at the receipt when the goods used are counted from an earlier one. At average cost they are mixed,
        so part of the difference would disappear. It also leaves goods returned to stock at their old value."""
        if skip_check or not _repricing(self.env):
            return super()._set_value(recompute_date=recompute_date, skip_check=skip_check)
        changed = self.browse()
        # Finance posts the bill without any right to change stock documents.
        for company, moves in self.sudo().grouped('company_id').items():
            moves = moves.with_company(company)
            moves = moves.filtered(lambda move: (move.is_in or move.is_dropship)
                                   and company.currency_id.compare_amounts(move._get_value(), move.value))
            lock_records(moves.product_id, touch=True)
            for product, received in moves.grouped('product_id').items():
                start, later = recompute_date, self.browse()
                if product.cost_method == 'average':
                    start = min(received.mapped('date'))
                    later = moves.search([('product_id', '=', product.id), ('company_id', '=', company.id), ('is_out', '=', True),
                                          ('date', '>=', start)], limit=1)
                found = super(StockMove, received | later)._set_value(recompute_date=start if later else recompute_date)
                back = found.returned_move_ids.filtered(lambda move: move.state == 'done' and move.is_in)
                changed |= found | back._set_value()
        return changed

    def write(self, values):
        token = _repricing(self.env)
        if not token or set(values) != {'value'}:
            return super().write(values)
        posted = self.filtered(lambda move: move.state == 'done' and move.account_move_id)
        # A standard cost does not follow the supplier's price.
        same = posted.filtered(lambda move: move.product_id.with_company(move.company_id).cost_method == 'standard'
                               or not move.company_currency_id.compare_amounts(values['value'], move.value))
        for move in posted - same:
            token.before.setdefault(move.id, move.value)
        rest = self - same
        return not rest or super(StockMove, rest.with_context(_jakh_material_posting=_MATERIAL_POST)).write(values)

    def _jakh_price_follows(self):
        """The movements whose journal follows a new price by itself. An addon with its own cost check takes its own out."""
        return self

    def _jakh_cost_accounts(self):
        """(debit, credit) of the movement's own journal, with their analytic distribution. Later settings do not matter."""
        lines = self.account_move_id.line_ids.filtered(lambda line: line.stock_move_id == self)
        debit, credit = lines.filtered(lambda line: line.balance > 0), lines.filtered(lambda line: line.balance < 0)
        if len(debit) == len(credit) == 1:
            return [(line.account_id.id, line.analytic_distribution) for line in (debit, credit)]
        # Worth nothing when it was posted, or a movement whose journal items do not name it.
        credit, debit = self._get_account_move_line_vals()
        charged = self._jakh_cost_fact().account_move_line_id
        return [(line['account_id'], charged.analytic_distribution if charged.account_id.id == line['account_id']
                 else line.get('analytic_distribution')) for line in (debit, credit)]

    @api.model
    def _jakh_post_price_changes(self, before, documents, date):
        changed = self.sudo().browse(before).exists()._jakh_price_follows()
        for company, moves in changed.grouped('company_id').items():
            moves = moves.with_company(company)
            currency = company.currency_id
            changes = {move: currency.round((move.value - before[move.id]) * (1 if move.is_in else -1)) for move in moves.sorted('id')}
            changes = {move: amount for move, amount in changes.items() if not currency.is_zero(amount)}
            if changes:
                entry = self._jakh_price_journal(company, changes, documents, date)
                refused = defaultdict(float)
                for move in changes:
                    for project, amount in move._jakh_charge_price_change(entry):
                        refused[project] += amount
                self._jakh_price_note(company, changes, documents, entry, refused)
                self.browse([move.id for move in changes])._jakh_price_changed()

    def _jakh_price_changed(self):
        """For documents that keep the cost of a movement. Called after the difference is posted."""

    def _jakh_price_journal(self, company, changes, documents, date):
        """One entry, on the document's date but never before the journals it corrects or a stock closing."""
        closed = fields.Date.to_date(company._get_last_closing_date())
        journals = [move.account_move_id for move in changes]
        lines = []
        for move, amount in changes.items():
            # A closed project takes no more cost, on its account either.
            closed_project = move._jakh_cost_fact().project_id.jakh_workflow_closed
            for (account, analytic), balance in zip(move._jakh_cost_accounts(), (amount, -amount)):
                lines.append(Command.create({
                    'account_id': account, 'balance': balance, 'analytic_distribution': not closed_project and analytic or False, 'stock_move_id': move.id,
                    'product_id': move.product_id.id, 'name': '%s - %s' % (move.reference or move.display_name, move.product_id.name)}))
        entry = self.env['account.move'].sudo().with_company(company).with_context(_jakh_material_posting=_MATERIAL_POST).create({
            'move_type': 'entry', 'company_id': company.id, 'line_ids': lines,
            'journal_id': (company.account_stock_journal_id or journals[0].journal_id).id,
            'date': max([date, closed] + [journal.date for journal in journals]),
            'ref': _('Price change: %s', ', '.join(documents.mapped('display_name')))})
        entry._post(soft=False)
        return entry

    def _jakh_cost_source(self):
        """The document that charged this movement to a project."""
        return self

    def _jakh_cost_fact(self):
        """The entry that first charged this movement to a project, if any did."""
        source = self._jakh_cost_source()
        return self.env['jakh.project.control.entry'].sudo().search([
            ('source_model', '=', source._name), ('source_id', '=', source.id), ('entry_type', '=', 'actual_cost')], order='id', limit=1)

    def _jakh_charge_price_change(self, entry):
        """Charge the difference where the original cost went. Returns [(project, amount)] when that project is closed."""
        self.ensure_one()
        source = self._jakh_cost_source()
        entries = self.env['jakh.project.control.entry'].sudo().with_company(entry.company_id)
        original = self._jakh_cost_fact().with_env(entries.env)
        if not original:
            return []
        account = original.account_move_line_id.account_id.id or self._jakh_cost_accounts()[bool(self.is_in)][0]
        expense = entry.line_ids.filtered(lambda line: line.stock_move_id == self and line.account_id.id == account)
        if original.project_id.jakh_workflow_closed:
            return [(original.project_id, expense.balance)]
        fact = entries._record(
            name=entry.name, company=entry.company_id, project=original.project_id, wbs=original.wbs_id, entry_type='actual_cost',
            amount=expense.balance, source_model=source._name, source_id=source.id, source_key='stock.move:%s:price:%s' % (self.id, entry.id),
            entry_date=entry.date, contract=original.contract_id, contract_line=original.contract_line_id,
            location=original.location_id, discipline=original.discipline_id, reverses=original.source_key, notes=entry.ref)
        fact._attach_posting(expense)
        return []

    def _jakh_price_note(self, company, changes, documents, entry, refused):
        money = company.currency_id.format
        author = self.env.user.partner_id.id
        for document in documents.sudo():
            lines = document.invoice_line_ids.purchase_line_id if document._name == 'account.move' else document.order_line \
                if document._name == 'purchase.order' else document.line_ids.purchase_line_id
            total = sum(-amount if move.is_in else amount for move, amount in changes.items() if move.product_id in lines.product_id)
            body = _('Some of these goods were already used. Their cost changed by %(amount)s, posted in %(entry)s.',
                     amount=money(total), entry=entry.name)
            for project, amount in refused.items():
                body += ' ' + _('%(project)s is closed, so %(amount)s was not added to its cost.',
                                project=project.display_name, amount=money(amount))
            document.message_post(body=body, author_id=author)
