"""Items lent to projects: charges, loss and damage, and their value (31 October 2026, plan E5; owner
decisions 5, 10 and 11; critique 28 and 33).

Returnable items (scaffold, props, fence panels) and tools tracked by serial number are lent to a project
and held at its "Returnable items on site", company stock outside its store (jakh_operations). They move
on transfers between sites (transfers.py) and are charged by internal hire charges:
- by quantity and days, month by month: the quantity held at the end of each day, from the opening balance
  and the dated, completed stock moves of the location (no daily snapshot is kept), counted as decision 6
  counts a rate's basis: working days on the company calendar without its public holidays for day and week
  rates, the calendar month (or 26 working days) for month rates. The rate is the approved internal rate
  card of the item's product category (or its parent's) in force on the month's first day, charged to the
  project's WBS line for returnable items;
- tools counted by quantity once, when they arrive on a project: a share of their value, capped per item,
  both Finance's company settings (decision 5). They are not charged by days.
Each charge prepares a verified plant feed on Finance's journal and accounts for returnable items: Dr the
project's cost (project analytic) / Cr a recovery account on the plant cost centre. Months that have ended
are charged by the monthly run or "Prepare internal hire charges"; a month is charged once (Finance corrects
an accepted charge through a cost correction of its feed), and a transfer dated back into a charged month is
refused (transfers.py), so a charged month's quantity does not change after it.

Loss and damage (decision 11). An item lost on site, or damaged beyond fair wear, is written off to the
project that held it: the plant team confirms what happened (quantities only, decision 2) and Finance
approves the cost. An item tracked by serial or lot number names it, and that very number leaves stock. A lost item leaves stock for Finance's loss location, which posts its stock value as the
project's cost; a damaged item stays and the project pays its assessed repair cost, credited to the
recovery account. Both reach the ledger as actual cost with the cost source "Loss or damage". Whoever
submitted a write-off neither confirms nor approves it, and the confirmation and the approval are given
by different people.

Value over time (decision 10; critique 28). Returnable stock is written down each month over its product
category's useful life (months), a Finance-only setting: straight line, so each month takes the unit cost
divided by the months left. Stock is pooled at one unit cost, so the months left are weighted by value: stock
added since the last write-down brings a whole life for the value it added, and a product written down to
nothing and restocked starts again. The monthly run prepares the write-down, one month at a time; Finance
posts it, which lowers the items' unit cost (a native valuation record) and posts the same amount from the
stock valuation account to Finance's write-down account, on the plant cost centre. Posting locks the items
and refuses a write-down whose costs or quantities changed since it was prepared: Finance prepares it again.
Items at first-in-first-out cost are not written down: their category is set to average or standard cost
first.
"""
import logging
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.float_utils import float_compare, float_round

from odoo.addons.jakh_operations.models.cost_control import product_cost_type
from odoo.addons.jakh_operations.models.execution_controls import SERVER_FEED
from odoo.addons.jakh_operations.models.procurement import FINANCIAL, form_action, lock_records, require_role

from .diary_plant import refuse_read_only
from .plant_categories import EXPENSE_ACCOUNT_TYPES
from .transfers import ITEM_CLASSES, TRANSFER_ROLES, check_tracked_item, reserve_items

_logger = logging.getLogger(__name__)

# Lent items charged by quantity and days (decision 5); tools counted by quantity are charged once.
DAY_CLASSES = ('returnable', 'serialised')
FINANCE = 'jakh_core.group_finance'


def local_day_end(day, zone):
    """The naive UTC moment at which local ``day`` ends."""
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone).astimezone(ZoneInfo('UTC')).replace(tzinfo=None)


class ProductCategory(models.Model):
    _inherit = 'product.category'

    jakh_useful_life_months = fields.Integer(string='Useful life of returnable items (months)', groups=FINANCE,
                                             help='Returnable items of this category are written down each month over this many months '
                                                  '(straight line). Empty: the parent category\'s; zero everywhere: not written down. '
                                                  'Finance sets it.')

    def write(self, values):
        # Finance may set the useful life on categories it cannot otherwise change (decision 10).
        if (not self.env.su and set(values) - {'jakh_useful_life_months'}
                and not self.env.user.has_group('product.group_product_manager')):
            raise AccessError(self.env._('Only product managers change product categories; Finance sets the useful life of returnable items.'))
        return super().write(values)

    def _jakh_useful_life(self):
        category = self[:1].sudo()
        while category:
            if category.jakh_useful_life_months:
                return category.jakh_useful_life_months
            category = category.parent_id
        return 0


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_returnable_journal_id = fields.Many2one('account.journal', string='Journal for returnable items', groups=FINANCE,
                                                 domain="[('type', '=', 'general')]",
                                                 help='The journal of internal hire charges for items lent to projects, and of damage charged to them.')
    jakh_returnable_expense_account_id = fields.Many2one('account.account', string='Project cost of returnable items', groups=FINANCE,
                                                         help='The expense account projects are charged on for items lent to them.')
    jakh_returnable_recovery_account_id = fields.Many2one('account.account', string='Recovery of returnable items', groups=FINANCE,
                                                          help='An expense account credited on the plant cost centre with what projects '
                                                               'pay for items lent to them, so plant cost shows net of it.')
    jakh_tool_assignment_percent = fields.Float(string='Tool assignment charge (% of value)', groups=FINANCE,
                                                help='Tools counted by quantity are charged once, when they arrive on a project: this share '
                                                     'of their unit cost per item. Zero: not charged.')
    jakh_tool_assignment_cap = fields.Monetary(string='Tool assignment charge cap (per item)', currency_field='currency_id', groups=FINANCE,
                                               help='The most a tool\'s one-off assignment charge is per item. Zero: no cap.')
    jakh_returnable_loss_location_id = fields.Many2one('stock.location', string='Lost returnable items', groups=FINANCE,
                                                       domain="[('usage', '=', 'inventory')]",
                                                       help='Where items lost on site are written off to: a location with an expense '
                                                            'valuation account, so their stock value becomes the project\'s cost.')
    jakh_returnable_writedown_account_id = fields.Many2one('account.account', string='Write-down of returnable items', groups=FINANCE,
                                                           help='The expense account the monthly write-down of returnable stock is posted to.')

    def _jakh_returnable_accounts(self):
        """(journal, project cost account, recovery account) for items lent to projects."""
        self.ensure_one()
        company = self.sudo()
        if not (company.jakh_returnable_journal_id and company.jakh_returnable_expense_account_id
                and company.jakh_returnable_recovery_account_id):
            raise UserError(self.env._('Finance sets the journal and accounts for returnable items (Purchase settings, Internal plant hire) '
                                       'before items lent to projects are charged.'))
        return company.jakh_returnable_journal_id, company.jakh_returnable_expense_account_id, company.jakh_returnable_recovery_account_id

    @api.constrains('jakh_returnable_recovery_account_id', 'jakh_returnable_writedown_account_id', 'jakh_tool_assignment_percent',
                    'jakh_tool_assignment_cap')
    def _check_returnable_settings(self):
        for company in self.sudo():
            for account in company.jakh_returnable_recovery_account_id | company.jakh_returnable_writedown_account_id:
                if account.account_type not in EXPENSE_ACCOUNT_TYPES:
                    raise ValidationError(self.env._('The recovery and write-down of returnable items use expense accounts.'))
            if not 0 <= company.jakh_tool_assignment_percent <= 100 or company.jakh_tool_assignment_cap < 0:
                raise ValidationError(self.env._('The tool assignment charge is a share between zero and 100%, and its cap is not negative.'))


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_returnable_journal_id = fields.Many2one(related='company_id.jakh_returnable_journal_id', readonly=False, groups=FINANCE)
    jakh_returnable_expense_account_id = fields.Many2one(related='company_id.jakh_returnable_expense_account_id', readonly=False, groups=FINANCE)
    jakh_returnable_recovery_account_id = fields.Many2one(related='company_id.jakh_returnable_recovery_account_id', readonly=False,
                                                          groups=FINANCE)
    jakh_tool_assignment_percent = fields.Float(related='company_id.jakh_tool_assignment_percent', readonly=False, groups=FINANCE)
    jakh_tool_assignment_cap = fields.Monetary(related='company_id.jakh_tool_assignment_cap', readonly=False, groups=FINANCE)
    jakh_returnable_loss_location_id = fields.Many2one(related='company_id.jakh_returnable_loss_location_id', readonly=False, groups=FINANCE)
    jakh_returnable_writedown_account_id = fields.Many2one(related='company_id.jakh_returnable_writedown_account_id', readonly=False,
                                                           groups=FINANCE)


class EquipmentRate(models.Model):
    _inherit = 'jakh.equipment.rate'

    @api.model
    def _jakh_product_rate_for(self, product, company, day):
        """The approved card in force on ``day`` for an item lent to projects: its product category's, or the
        nearest parent's."""
        category = product.sudo().categ_id
        Rate = self.sudo()
        while category:
            rate = Rate.search([('company_id', '=', company.id), ('state', '=', 'approved'), ('product_category_id', '=', category.id),
                                ('date_from', '<=', day), '|', ('date_to', '=', False), ('date_to', '>=', day)], limit=1)
            if rate:
                return rate
            category = category.parent_id
        return Rate.browse()


class ResourceCharge(models.Model):
    _inherit = 'jakh.resource.charge'

    @api.model
    def _jakh_item_changes(self, location, product):
        """(date, quantity in or out) of ``product`` at ``location``, from its completed stock moves, by date."""
        moves = self.env['stock.move'].sudo().search([
            ('product_id', '=', product.id), ('state', '=', 'done'), '|', ('location_id', '=', location.id),
            ('location_dest_id', '=', location.id)], order='date, id')
        return [(move.date, move.product_qty if move.location_dest_id == location else -move.product_qty) for move in moves
                if move.location_id != move.location_dest_id]

    @api.model
    def _jakh_item_quantity(self, location, product, start, end, basis, company, changes=None):
        """Quantity x days of ``product`` held at ``location`` over the local days ``start`` to ``end``, in the
        rate basis' unit: the quantity at the end of each day, from the dated, completed stock moves."""
        zone = ZoneInfo(company.tz or 'Asia/Dubai')
        if changes is None:
            changes = self._jakh_item_changes(location, product)
        calendar = company.resource_calendar_id.sudo()
        month_days = (start + relativedelta(day=31)).day
        total, day, index, held = 0.0, start, 0, 0.0
        while day <= end:
            day_end = local_day_end(day, zone)
            while index < len(changes) and changes[index][0] < day_end:
                held += changes[index][1]
                index += 1
            if held > 0:
                if basis == 'month' and not company.jakh_plant_month_26_days:
                    weight = 1 / month_days
                else:
                    begin = datetime.combine(day, time.min, tzinfo=zone)
                    working = calendar.get_work_duration_data(
                        begin, begin + timedelta(days=1), compute_leaves=True,
                        domain=[('count_as', '=', 'absence'), ('company_id', 'in', [False, company.id])])['days'] if calendar else 1
                    weight = {'day': working, 'week': working / (calendar.days_per_week or 6) if calendar else working / 7,
                              'month': working / 26}[basis]
                total += held * weight
            day += timedelta(days=1)
        return float_round(total, precision_digits=4)

    @api.model
    def _jakh_prepare_returnables(self, company, projects=None):
        """Charge items lent to ``projects`` (default: every project of ``company`` with returnable items on
        site) by quantity and days for each month that has ended. Runs as superuser; callers check the role.
        Each item's moves are read once; months already charged, and months that start empty and see no move,
        are passed over without counting, so a run stays short however long the items have been lent.
        Returns (charges, reasons a project or item was not charged)."""
        created, held = self.browse(), []
        Project = self.env['project.project'].sudo()
        projects = (projects or Project.search([('company_id', '=', company.id), ('jakh_returnable_location_id', '!=', False)])).sudo()
        zone = ZoneInfo(company.tz or 'Asia/Dubai')
        today = datetime.now(zone).date()
        Move = self.env['stock.move'].sudo()
        for project in projects.filtered('jakh_returnable_location_id'):
            location = project.jakh_returnable_location_id
            moves = Move.search([('state', '=', 'done'), '|', ('location_id', '=', location.id), ('location_dest_id', '=', location.id)])
            for product in moves.product_id.filtered(lambda item: item.categ_id._jakh_tracking_class() in DAY_CLASSES):
                changes = self._jakh_item_changes(location, product)
                if not changes:
                    continue
                charged = set(self.sudo().search([('stock_location_id', '=', location.id), ('product_id', '=', product.id),
                                                   ('kind', '=', 'returnable'), ('correction_of_id', '=', False)]).mapped('period_start'))
                month = changes[0][0].replace(tzinfo=ZoneInfo('UTC')).astimezone(zone).date().replace(day=1)
                while month + relativedelta(day=31) < today:
                    end = month + relativedelta(day=31)
                    begin, finish = local_day_end(month - timedelta(days=1), zone), local_day_end(end, zone)
                    opening = sum(quantity for moment, quantity in changes if moment < begin)
                    moving = any(begin <= moment < finish for moment, _quantity in changes)
                    if month not in charged and (moving or float_compare(opening, 0, precision_digits=4) > 0):
                        try:
                            with self.env.cr.savepoint():
                                created |= self._jakh_charge_returnable_month(project, product, month, end, changes=changes)
                        except (UserError, ValidationError, AccessError) as error:
                            held.append('%s, %s: %s' % (project.display_name, product.display_name, error.args[0] if error.args else error))
                            break
                    month = end + timedelta(days=1)
        return created, held

    @api.model
    def _jakh_charge_returnable_month(self, project, product, start, end, changes=None):
        """One month of ``product`` held at ``project``'s returnable items on site, and its feed."""
        _ = self.env._
        location = project.jakh_returnable_location_id
        Charge = self.sudo()
        if Charge.search_count([('stock_location_id', '=', location.id), ('product_id', '=', product.id), ('period_start', '=', start),
                                ('correction_of_id', '=', False), ('transfer_line_id', '=', False)]):
            return Charge.browse()
        company = project.company_id
        rate = self.env['jakh.equipment.rate']._jakh_product_rate_for(product, company, start)
        if not rate:
            # No approved card for its product category: lent free of charge.
            return Charge.browse()
        if rate.basis == 'hour':
            raise UserError(_('Items lent to projects are charged by day, week or month; the card for %s is per hour.',
                              product.categ_id.display_name))
        wbs = project.jakh_returnable_wbs_id
        if not wbs:
            raise UserError(_('Choose the WBS line of %s that pays for returnable items on site.', project.display_name))
        quantity = self._jakh_item_quantity(location, product, start, end, rate.basis, company, changes=changes)
        amount = company.currency_id.round(quantity * rate.unit_rate)
        if float_compare(quantity, 0, precision_digits=4) <= 0 or company.currency_id.is_zero(amount):
            return Charge.browse()
        charge = Charge.create({
            'company_id': company.id, 'project_id': project.id, 'wbs_id': wbs.id, 'kind': 'returnable', 'product_id': product.id,
            'stock_location_id': location.id, 'period_start': start, 'period_end': end, 'basis': rate.basis, 'quantity_source': 'period',
            'quantity': quantity, 'unit_rate': rate.unit_rate, 'rate_id': rate.id, 'amount': amount, 'cost_type': product_cost_type(product, wbs),
            'cost_source': 'internal_hire', 'prepared_by': self.env.uid, 'prepared_at': fields.Datetime.now()})
        charge._jakh_post()
        return charge

    @api.model
    def _jakh_charge_tool_assignment(self, line, moment):
        """Tools counted by quantity arriving on a project are charged once (decision 5): a share of their unit
        cost per item, at most the cap, both Finance's company settings."""
        transfer = line.transfer_id.sudo()
        project = transfer.to_project_id.sudo()
        company = transfer.company_id.sudo()
        currency = company.currency_id
        if company.jakh_tool_assignment_percent <= 0:
            return self.browse()
        each = line.product_id.with_company(company).sudo().standard_price * company.jakh_tool_assignment_percent / 100
        if company.jakh_tool_assignment_cap:
            each = min(each, company.jakh_tool_assignment_cap)
        each = currency.round(each)
        amount = currency.round(each * line.quantity)
        if currency.is_zero(amount):
            return self.browse()
        day = moment.replace(tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo(company.tz or 'Asia/Dubai')).date()
        wbs = project.jakh_returnable_wbs_id
        charge = self.sudo().create({
            'company_id': company.id, 'project_id': project.id, 'wbs_id': wbs.id, 'kind': 'assignment', 'product_id': line.product_id.id,
            'stock_location_id': project.jakh_returnable_location_id.id, 'transfer_line_id': line.id, 'period_start': day,
            'period_end': day, 'basis': 'assignment', 'quantity_source': 'period', 'quantity': line.quantity, 'unit_rate': each,
            'amount': amount, 'cost_type': product_cost_type(line.product_id, wbs), 'cost_source': 'internal_hire',
            'reason': self.env._('Tools assigned on %s', transfer.name), 'prepared_by': self.env.uid, 'prepared_at': fields.Datetime.now()})
        charge._jakh_post()
        return charge


class ProjectControlEntry(models.Model):
    _inherit = 'jakh.project.control.entry'

    @api.model
    def _jakh_infer_cost_source(self, entry_type, source_model, source):
        if source_model == 'jakh.project.actual.feed' and source:
            feed = source.sudo()
            if self.env['jakh.returnable.writeoff'].sudo().search_count([('feed_id', '=', (feed.correction_of_id or feed).id)]):
                # Damage beyond fair wear charged to the project that held the item (decision 11).
                return 'loss'
        return super()._jakh_infer_cost_source(entry_type, source_model, source)


class StockMove(models.Model):
    _inherit = 'stock.move'

    jakh_writeoff_id = fields.Many2one('jakh.returnable.writeoff', string='Write-off', readonly=True, index='btree_not_null', copy=False)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su and any(values.get('jakh_writeoff_id') for values in values_list):
            raise AccessError(self.env._('Write-offs of returnable items move their items themselves.'))
        return super().create(values_list)

    def _get_analytic_distribution(self):
        self.ensure_one()
        account = self.jakh_writeoff_id.project_id.account_id
        return {str(account.id): 100} if account else super()._get_analytic_distribution()

    def _jakh_cost_source(self):
        return self.jakh_writeoff_id or super()._jakh_cost_source()

    def _jakh_price_changed(self):
        super()._jakh_price_changed()
        for move in self.filtered('jakh_writeoff_id'):
            super(ReturnableWriteOff, move.jakh_writeoff_id.sudo()).write({'amount': abs(move.value)})


class ReturnableWriteOff(models.Model):
    _name = 'jakh.returnable.writeoff'
    _description = 'Returnable items lost or damaged on site'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'id desc'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: self.env._('New'))
    project_id = fields.Many2one('project.project', string='Project', required=True, index=True, tracking=True,
                                 help='The project that held the items: it pays for the loss or damage (decision 11).')
    company_id = fields.Many2one(related='project_id.company_id', store=True, string='Company')
    currency_id = fields.Many2one(related='company_id.currency_id')
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line charged', required=True, check_company=True, tracking=True,
                             domain="[('project_id', '=', project_id), ('state', '=', 'released')]")
    product_id = fields.Many2one('product.product', string='Item', required=True, tracking=True, domain=[('is_storable', '=', True)])
    lot_id = fields.Many2one('stock.lot', string='Serial or lot number', tracking=True, domain="[('product_id', '=', product_id)]",
                             help='For an item tracked by serial or lot number: the one lost or damaged.')
    quantity = fields.Float(string='Quantity', required=True, default=1, digits='Product Unit', tracking=True)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    kind = fields.Selection([('lost', 'Lost'), ('damaged', 'Damaged beyond fair wear')], string='What happened', required=True,
                            default='damaged', tracking=True,
                            help='Lost: the items leave stock and their stock value is charged. Damaged: they stay, and their assessed '
                                 'repair cost is charged.')
    reason = fields.Text(string='What happened, and the evidence', required=True)
    assessed_cost = fields.Monetary(string='Assessed repair cost', groups=FINANCIAL, tracking=True, copy=False,
                                    help='For damaged items: what the repair costs, which the project pays. Finance approves it.')
    amount = fields.Monetary(string='Charged to the project', readonly=True, groups=FINANCIAL, copy=False)
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted'), ('confirmed', 'Confirmed by the plant team'),
                              ('done', 'Charged'), ('rejected', 'Rejected')], string='Status', default='draft', required=True,
                             readonly=True, tracking=True, copy=False)
    submitted_by = fields.Many2one('res.users', string='Submitted by', readonly=True, copy=False)
    confirmed_by = fields.Many2one('res.users', string='Confirmed by', readonly=True, copy=False)
    confirmed_at = fields.Datetime(string='Confirmed on', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', string='Approved by Finance', readonly=True, copy=False)
    approved_at = fields.Datetime(string='Approved on', readonly=True, copy=False)
    move_id = fields.Many2one('stock.move', string='Stock move', readonly=True, copy=False, groups='stock.group_stock_user')
    feed_id = fields.Many2one('jakh.project.actual.feed', string='Actual-cost feed', readonly=True, copy=False, groups=FINANCIAL)

    _server_fields = {'state', 'submitted_by', 'confirmed_by', 'confirmed_at', 'approved_by', 'approved_at', 'move_id', 'feed_id', 'amount'}

    @api.onchange('project_id')
    def _onchange_project_wbs(self):
        if self.project_id and not self.wbs_id:
            self.wbs_id = self.project_id.jakh_returnable_wbs_id

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        if any(set(values) & self._server_fields for values in values_list):
            raise AccessError(self.env._('The status of a write-off is set by its actions.'))
        for values in values_list:
            values['name'] = self.env['ir.sequence'].next_by_code('jakh.returnable.writeoff') or self.env._('New')
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('The status of a write-off is set by its actions.'))
            for row in self:
                if row.state == 'draft':
                    require_role(self.env, TRANSFER_ROLES)
                elif row.state in ('submitted', 'confirmed') and set(values) <= {'assessed_cost', 'message_main_attachment_id'}:
                    # The repair cost is assessed by people with financial data while the plant team confirms.
                    require_role(self.env, ['group_finance', 'group_manager', 'group_project_manager'])
                else:
                    raise UserError(self.env._('A submitted write-off changes only its assessed repair cost.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(self.env._('Only a draft write-off can be deleted.'))
        return super().unlink()

    @api.constrains('project_id', 'wbs_id', 'product_id', 'quantity', 'lot_id')
    def _check_writeoff(self):
        for row in self:
            if row.wbs_id.project_id != row.project_id:
                raise ValidationError(self.env._('The WBS line charged belongs to the project that held the items.'))
            if row.quantity <= 0:
                raise ValidationError(self.env._('Write off a positive quantity.'))
            if row.product_id.sudo().categ_id._jakh_tracking_class() not in ITEM_CLASSES:
                raise ValidationError(self.env._('%s is not lent to projects: a material request charges it when issued.',
                                                 row.product_id.display_name))
            check_tracked_item(row.product_id, row.lot_id, row.quantity)

    def _jakh_transition(self, **values):
        for row in self:
            super(ReturnableWriteOff, row.sudo()).write(values)
            self.env['jakh.audit.event']._append(row.company_id, 'returnable_writeoff.' + row.state, row, {
                'product': row.product_id.id, 'quantity': row.quantity, 'kind': row.kind})
        return True

    def _jakh_held(self):
        """The quantity of the item (of its serial or lot number) held at the project's returnable items on site."""
        self.ensure_one()
        location = self.project_id.sudo().jakh_returnable_location_id
        if not location:
            return 0.0
        if self.lot_id:
            return self.env['stock.quant'].sudo()._get_available_quantity(self.product_id, location, lot_id=self.lot_id, strict=True)
        return self.env['stock.quant'].sudo()._get_available_quantity(self.product_id, location)

    def action_submit(self):
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        for row in self:
            lock_records(row)
            if row.state != 'draft' or not (row.reason or '').strip():
                raise UserError(self.env._('Submit a draft write-off with what happened.'))
            if row.uom_id.compare(row.quantity, row._jakh_held()) > 0:
                raise UserError(self.env._('%(project)s holds less than %(quantity)s of %(item)s on site.', project=row.project_id.display_name,
                                           quantity=row.quantity, item=row.product_id.display_name))
            row._jakh_transition(state='submitted', submitted_by=self.env.uid)
        return True

    def action_confirm(self):
        """The plant team (or a Director) confirms the loss or the damage beyond fair wear."""
        require_role(self.env, ['group_plant', 'group_manager'])
        refuse_read_only(self.env)
        for row in self:
            lock_records(row, budget=True)
            if row.state != 'submitted':
                raise UserError(self.env._('Confirm a submitted write-off.'))
            if self.env.user == row.submitted_by:
                raise UserError(self.env._('Whoever submitted a write-off does not confirm it.'))
            row._jakh_transition(state='confirmed', confirmed_by=self.env.uid, confirmed_at=fields.Datetime.now())
        return True

    def action_reject(self):
        require_role(self.env, ['group_plant', 'group_manager', 'group_finance'])
        refuse_read_only(self.env)
        for row in self:
            lock_records(row, budget=True)
            if row.state not in ('submitted', 'confirmed'):
                raise UserError(self.env._('Reject a write-off waiting for confirmation or approval.'))
            row._jakh_transition(state='rejected')
        return True

    def action_approve(self):
        """Finance approves the cost: the project that held the items is charged."""
        require_role(self.env, ['group_finance'])
        refuse_read_only(self.env)
        _ = self.env._
        for row in self:
            lock_records(row)
            row.project_id._jakh_assert_open()
            if row.state != 'confirmed':
                raise UserError(_('Approve a write-off the plant team confirmed.'))
            if self.env.user in (row.submitted_by | row.confirmed_by):
                raise UserError(_('Finance approves a write-off it neither submitted nor confirmed.'))
            if row.kind == 'lost':
                row._jakh_post_loss()
            else:
                row._jakh_post_damage()
            row._jakh_transition(state='done', approved_by=self.env.uid, approved_at=fields.Datetime.now())
        return True

    def _jakh_post_loss(self):
        """The lost items leave stock for Finance's loss location; their stock value is the project's cost."""
        self.ensure_one()
        _ = self.env._
        company = self.company_id.sudo()
        loss = company.jakh_returnable_loss_location_id
        location = self.project_id.sudo().jakh_returnable_location_id
        if not loss or not loss.valuation_account_id or loss.valuation_account_id.account_type not in EXPENSE_ACCOUNT_TYPES:
            raise UserError(_('Finance chooses the location for lost returnable items, with an expense valuation account '
                              '(Purchase settings, Internal plant hire).'))
        product = self.product_id
        move = self.env['stock.move'].sudo().with_company(company).create({
            'product_id': product.id, 'product_uom_qty': self.quantity, 'uom_id': product.uom_id.id, 'location_id': location.id,
            'location_dest_id': loss.id, 'company_id': company.id, 'origin': self.name, 'reference': self.name, 'jakh_writeoff_id': self.id})
        move._action_confirm()
        # The lost serial or lot number leaves stock, not one the reservation picks.
        reserve_items(move, self.quantity, location, self.lot_id)
        move.picked = True
        move._action_done()
        journal = move.account_move_id
        expense = journal.line_ids.filtered(lambda line: line.account_id == loss.valuation_account_id)
        if journal.state != 'posted' or len(expense) != 1:
            raise UserError(_('Finance must configure perpetual stock valuation for %s before lost items are charged.', product.display_name))
        entry = self.env['jakh.project.control.entry']._record(
            name=self.name, company=self.company_id, project=self.project_id, wbs=self.wbs_id, entry_type='actual_cost',
            amount=expense.balance, quantity=self.quantity, source_model=self._name, source_id=self.id,
            source_key='%s:%s:loss' % (self._name, self.id), entry_date=journal.date,
            cost_type=product_cost_type(product, self.wbs_id), cost_source='loss',
            notes=_('Lost on site: %(quantity)s %(item)s', quantity=self.quantity, item=product.display_name))
        entry._attach_posting(expense)
        super(ReturnableWriteOff, self.sudo()).write({'move_id': move.id, 'amount': expense.balance})

    def _jakh_post_damage(self):
        """The damaged items stay; the project pays their assessed repair cost, credited to the recovery account."""
        self.ensure_one()
        _ = self.env._
        record = self.sudo()
        if not record.company_id.currency_id.compare_amounts(record.assessed_cost, 0) > 0:
            raise UserError(_('Give the assessed repair cost of the damaged items before approving.'))
        journal, expense, recovery = record.company_id._jakh_returnable_accounts()
        product = record.product_id
        Feed = self.env['jakh.project.actual.feed'].sudo().with_company(record.company_id).with_context(_jakh_server_feed=SERVER_FEED)
        feed = Feed.create({
            'name': record.name, 'source_system': 'plant', 'actual_type': 'plant', 'cost_type': product_cost_type(product, record.wbs_id),
            'external_id': 'writeoff:%s' % record.id, 'source_reference': _('Damage beyond fair wear: %s', product.display_name),
            'project_id': record.project_id.id, 'wbs_id': record.wbs_id.id, 'work_date': fields.Date.context_today(self),
            'resource_reference': product.default_code or product.name, 'quantity': record.quantity, 'unit_label': 'items',
            'amount': record.assessed_cost, 'journal_id': journal.id, 'expense_account_id': expense.id, 'offset_account_id': recovery.id})
        feed.action_submit()
        super(ReturnableWriteOff, record).write({'feed_id': feed.id, 'amount': record.assessed_cost})
        # Finance's approval is the acceptance of its cost: posted now, as Finance.
        self.env['jakh.project.actual.feed'].browse(feed.id).action_accept()

    def action_open_feed(self):
        self.ensure_one()
        return form_action(self.feed_id)


class ReturnableWriteDown(models.Model):
    _name = 'jakh.returnable.writedown'
    _description = 'Monthly write-down of returnable items'
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'period_start desc, id desc'

    name = fields.Char(string='Write-down', required=True, readonly=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    period_start = fields.Date(string='Month', required=True, readonly=True)
    period_end = fields.Date(string='To', required=True, readonly=True)
    line_ids = fields.One2many('jakh.returnable.writedown.line', 'writedown_id', string='Items written down', readonly=True)
    amount = fields.Monetary(string='Write-down', compute='_compute_amount', store=True)
    note = fields.Text(string='Not written down', readonly=True)
    state = fields.Selection([('draft', 'Prepared'), ('posted', 'Posted'), ('cancelled', 'Cancelled')], string='Status', default='draft',
                             required=True, readonly=True, tracking=True)
    prepared_by = fields.Many2one('res.users', string='Prepared by', readonly=True)
    posted_by = fields.Many2one('res.users', string='Posted by', readonly=True)
    posted_at = fields.Datetime(string='Posted on', readonly=True)
    account_move_id = fields.Many2one('account.move', string='Journal entry', readonly=True, check_company=True)

    _one_per_month = models.UniqueIndex("(company_id, period_start) WHERE state != 'cancelled'",
                                        'A month of returnable stock is written down once.')

    @api.depends('line_ids.amount')
    def _compute_amount(self):
        for row in self:
            row.amount = sum(row.line_ids.mapped('amount'))

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            raise AccessError(self.env._('Write-downs are prepared by JAKH from returnable stock.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and set(values) - {'message_main_attachment_id'}:
            raise AccessError(self.env._('A write-down does not change: Finance posts or cancels it.'))
        return super().write(values)

    def unlink(self):
        raise UserError(self.env._('Write-downs are kept; cancel one that is not posted.'))

    @api.model
    def _jakh_stock_quantities(self, company, products=None):
        """{product: quantity} of ``company``'s stock in internal and transit locations: what its value is on."""
        domain = [('company_id', '=', company.id), ('location_id.usage', 'in', ('internal', 'transit')), ('quantity', '!=', 0)]
        if products is not None:
            domain.append(('product_id', 'in', products.ids))
        return {product: quantity for product, quantity in self.env['stock.quant'].sudo()._read_group(domain, ['product_id'], ['quantity:sum'])}

    @api.model
    def _jakh_months_left(self, product, company, life, value):
        """The useful life left of ``product``'s stock, now worth ``value``, in months. Each write-down takes a
        month; stock added since the last one (its value grew) brings a whole life for the value it added, so
        the pool's life left is weighted by value. Restocking a product written down to nothing starts again."""
        last = self.env['jakh.returnable.writedown.line'].sudo().search(
            [('product_id', '=', product.id), ('company_id', '=', company.id), ('writedown_id.state', '=', 'posted')],
            order='period_start desc, id desc', limit=1)
        if not last:
            return float(life)
        # A useful life Finance changed since moves what is left by as much.
        left = max(last.months_left - 1 + life - last.useful_life_months, 0.0)
        before = last.quantity * last.unit_cost_after
        if company.currency_id.compare_amounts(value, before) > 0:
            left = (before * left + (value - before) * life) / value
        return float_round(left, precision_digits=2)

    @api.model
    def _jakh_prepare(self, company, period_start):
        """Prepare the write-down of ``company``'s returnable stock for the month starting ``period_start``:
        each item of a category with a useful life loses its unit cost divided by the months it has left.
        Months are written down in order: not while an earlier month waits for Finance, nor before one posted."""
        _ = self.env._
        Writedown = self.sudo()
        existing = Writedown.search([('company_id', '=', company.id), ('period_start', '=', period_start), ('state', '!=', 'cancelled')],
                                    limit=1)
        if existing:
            return existing
        waiting = Writedown.search([('company_id', '=', company.id), ('state', '=', 'draft'), ('period_start', '<', period_start)], limit=1)
        if waiting:
            raise UserError(_('%s waits for Finance: post or cancel it before the next month is written down.', waiting.name))
        if Writedown.search_count([('company_id', '=', company.id), ('state', '=', 'posted'), ('period_start', '>', period_start)]):
            raise UserError(_('A later month is written down already: %s is not written down any more.', period_start.strftime('%Y-%m')))
        period_end = period_start + relativedelta(day=31)
        Line = self.env['jakh.returnable.writedown.line'].sudo()
        precision = self.env['decimal.precision'].precision_get('Product Price')
        lines, skipped = [], []
        for product, quantity in self._jakh_stock_quantities(company).items():
            product = product.with_company(company)
            category = product.categ_id
            life = category._jakh_useful_life()
            if not life or category._jakh_tracking_class() not in ITEM_CLASSES or quantity <= 0:
                continue
            if product.cost_method == 'fifo':
                skipped.append(_('%s: first-in-first-out cost; set its category to average or standard cost.', product.display_name))
                continue
            cost = product.standard_price
            if cost <= 0:
                continue
            left = self._jakh_months_left(product, company, life, quantity * cost)
            if left <= 0:
                continue
            after = float_round(cost * (left - 1) / left, precision_digits=precision) if left > 1 else 0.0
            amount = company.currency_id.round(quantity * (cost - after))
            if company.currency_id.is_zero(amount):
                continue
            done = Line.search_count([('product_id', '=', product.id), ('company_id', '=', company.id), ('writedown_id.state', '=', 'posted')])
            lines.append(Command.create({'product_id': product.id, 'useful_life_months': life, 'months_before': done, 'months_left': left,
                                         'quantity': quantity, 'unit_cost_before': cost, 'unit_cost_after': after, 'amount': amount}))
        if not lines and not skipped:
            return Writedown.browse()
        return Writedown.create({
            'name': _('Write-down of returnable items, %s', period_start.strftime('%Y-%m')), 'company_id': company.id,
            'period_start': period_start, 'period_end': period_end, 'line_ids': lines, 'note': '\n'.join(skipped) or False,
            'prepared_by': self.env.uid})

    # List header buttons pass a recordset even when no rows are selected.
    def action_jakh_prepare(self):
        """Finance prepares the write-down of the month that ended last, for its current company."""
        require_role(self.env, ['group_finance'])
        refuse_read_only(self.env)
        company = self.env.company
        start = datetime.now(ZoneInfo(company.tz or 'Asia/Dubai')).date().replace(day=1) - relativedelta(months=1)
        writedown = self._jakh_prepare(company, start)
        if not writedown:
            raise UserError(self.env._('Nothing to write down: no returnable stock of a category with a useful life.'))
        return form_action(writedown)

    def action_prepare_again(self):
        """Finance prepares a waiting write-down again from today's costs and quantities: the prepared one is
        cancelled and its month prepared anew."""
        require_role(self.env, ['group_finance'])
        refuse_read_only(self.env)
        self.ensure_one()
        lock_records(self, budget=True)
        if self.state != 'draft':
            raise UserError(self.env._('Prepare again a write-down that is not posted.'))
        self.action_cancel()
        writedown = self._jakh_prepare(self.company_id, self.period_start)
        if not writedown:
            raise UserError(self.env._('Nothing to write down: no returnable stock of a category with a useful life.'))
        return form_action(writedown)

    @api.model
    def _cron_jakh_prepare(self):
        """Monthly: prepare the write-down of the month that ended, for Finance to post."""
        for company in self.env['res.company'].sudo().search([]):
            start = datetime.now(ZoneInfo(company.tz or 'Asia/Dubai')).date().replace(day=1) - relativedelta(months=1)
            try:
                with self.env.cr.savepoint():
                    if self.sudo()._jakh_prepare(company, start):
                        _logger.info('Returnable write-down prepared for %s', company.name)
            except UserError as error:
                _logger.warning('Returnable write-down not prepared for %s: %s', company.name, error.args[0] if error.args else error)
        return True

    def action_post(self):
        """Finance posts the write-down (decision 10): each item's unit cost falls, and the same amount moves
        from stock valuation to the write-down account, on the plant cost centre. The items are locked, and a
        write-down whose costs or quantities changed since it was prepared (a receipt, an issue, a cost
        update) is refused: Finance prepares it again, so the entry and the stock value move together."""
        require_role(self.env, ['group_finance'])
        refuse_read_only(self.env)
        _ = self.env._
        for row in self.sorted('period_start'):
            lock_records(row, budget=True)
            if row.state != 'draft':
                raise UserError(_('Post a prepared write-down.'))
            company = row.company_id.sudo()
            if self.sudo().search_count([('company_id', '=', company.id), ('state', '=', 'draft'), ('period_start', '<', row.period_start)]):
                raise UserError(_('Post the earlier months of returnable stock first.'))
            account = company.jakh_returnable_writedown_account_id
            if not account or not company.account_stock_journal_id:
                raise UserError(_('Finance chooses the write-down account of returnable items (Purchase settings, Internal plant hire) '
                                  'and the stock journal first.'))
            products = row.line_ids.product_id.with_company(company).sudo()
            lock_records(products, budget=True)
            quantities = self._jakh_stock_quantities(company, products)
            precision = self.env['decimal.precision'].precision_get('Product Price')
            for line in row.line_ids:
                product = line.product_id.with_company(company).sudo()
                if (float_compare(product.standard_price, line.unit_cost_before, precision_digits=precision)
                        or product.uom_id.compare(quantities.get(product, 0.0), line.quantity)):
                    raise UserError(_('The cost or the quantity of %(item)s changed since %(writedown)s was prepared: prepare it again.',
                                      item=product.display_name, writedown=row.name))
            centre = company.jakh_plant_analytic_account_id
            items = []
            for line in row.line_ids.filtered('amount'):
                product = line.product_id.with_company(company).sudo()
                valuation = product._get_product_accounts()['stock_valuation']
                if not valuation:
                    raise UserError(_('%s has no stock valuation account.', product.display_name))
                items += [
                    Command.create({'name': _('Write-down %s', product.display_name), 'account_id': account.id, 'product_id': product.id,
                                    'debit': line.amount, 'credit': 0.0,
                                    'analytic_distribution': {str(centre.id): 100} if centre else False}),
                    Command.create({'name': _('Write-down %s', product.display_name), 'account_id': valuation.id, 'product_id': product.id,
                                    'debit': 0.0, 'credit': line.amount}),
                ]
            move = self.env['account.move'].sudo().with_company(company).create({
                'move_type': 'entry', 'company_id': company.id, 'journal_id': company.account_stock_journal_id.id, 'ref': row.name,
                'date': fields.Date.context_today(self), 'line_ids': items}) if items else self.env['account.move']
            if move:
                move.action_post()
            Value = self.env['product.value'].sudo()
            for line in row.line_ids:
                product = line.product_id.with_company(company).sudo()
                known = Value.search([('product_id', '=', product.id), ('company_id', '=', company.id)]).ids
                product.standard_price = line.unit_cost_after
                # Only the valuation record this cost change made is the write-down's.
                value = Value.search([('product_id', '=', product.id), ('company_id', '=', company.id), ('id', 'not in', known)],
                                     order='id desc', limit=1)
                if value and move:
                    value.account_move_id = move
                line.sudo().product_value_id = value
            super(ReturnableWriteDown, row.sudo()).write({'state': 'posted', 'posted_by': self.env.uid, 'posted_at': fields.Datetime.now(),
                                                          'account_move_id': move.id})
            self.env['jakh.audit.event']._append(company, 'returnable_writedown.posted', row, {'amount': row.amount, 'move': move.id})
        return True

    def action_cancel(self):
        require_role(self.env, ['group_finance'])
        refuse_read_only(self.env)
        for row in self:
            if row.state != 'draft':
                raise UserError(self.env._('Only a prepared write-down is cancelled.'))
            super(ReturnableWriteDown, row.sudo()).write({'state': 'cancelled'})
            self.env['jakh.audit.event']._append(row.company_id, 'returnable_writedown.cancelled', row, {})
        return True


class ReturnableWriteDownLine(models.Model):
    _name = 'jakh.returnable.writedown.line'
    _description = 'Item of a monthly write-down'
    _order = 'writedown_id, product_id'

    writedown_id = fields.Many2one('jakh.returnable.writedown', string='Write-down', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='writedown_id.company_id', store=True, string='Company')
    currency_id = fields.Many2one(related='writedown_id.currency_id')
    product_id = fields.Many2one('product.product', string='Item', required=True, readonly=True)
    useful_life_months = fields.Integer(string='Useful life (months)', readonly=True)
    months_before = fields.Integer(string='Months written down before', readonly=True)
    period_start = fields.Date(related='writedown_id.period_start', store=True, string='Month')
    months_left = fields.Float(string='Months of life left', digits=(16, 2), readonly=True,
                               help='Before this write-down. Stock added since the last one brings a whole useful life for the value '
                                    'it added, so the months left are weighted by value.')
    quantity = fields.Float(string='Quantity', digits='Product Unit', readonly=True)
    unit_cost_before = fields.Float(string='Unit cost before', digits='Product Price', readonly=True)
    unit_cost_after = fields.Float(string='Unit cost after', digits='Product Price', readonly=True)
    amount = fields.Monetary(string='Write-down', readonly=True)
    product_value_id = fields.Many2one('product.value', string='Valuation record', readonly=True)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            raise AccessError(self.env._('Write-downs are prepared by JAKH from returnable stock.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            raise AccessError(self.env._('A write-down does not change: Finance posts or cancels it.'))
        return super().write(values)
