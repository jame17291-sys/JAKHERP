"""Advance recovery thresholds and advance payment guarantees (1 November 2026, plan M5; design 2.3 advance row and 2.8;
catalogue K05).

The advance stays a liability on the advance account, recovered by deductions from the client's certificates and
secured by a bank guarantee; none of that changes. What this adds:
- Recovery thresholds on the contract, as shares of its original contract value (Finance sets them with the rest of
  the finance policy, before approval): recovery runs at the recovery rate on the part of the certified gross above
  "Recovery starts at", and the certificate that takes the certified gross to "Recovered in full by" recovers what is
  left, as far as its period gross allows (services.certificate_amounts). Both empty, the default, recovery is the
  rate on every certificate, exactly as before.
- An advance payment guarantee names the advance it secures. Its advance not yet recovered (the advance less what
  certificates recovered, shared over a contract's advances oldest first) is what the guarantee may be reduced to; a
  guarantee that names no advance uses the contract's advances together. 28 days before such a guarantee expires
  while its advance is not fully recovered, its responsible person gets a to-do, once per expiry date, to have it
  extended. Data quality (Z09) lists live advance guarantees that name no advance.
- Advance recovery and guarantee balance (K05, ``jakh.advance.recovery``): one row per advance with what was recovered,
  what is outstanding and the live guarantees that secure it, plus one row per live advance guarantee that names no
  advance, so totals by contract hold both. Read-only SQL; amounts for people with financial data.
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL

from .procurement import FINANCIAL, require_role
from .report_datasets import flush_fields
from .site_controls import BankGuarantee as BaseGuarantee, _GUARANTEE_TRANSITION
from .execution_controls import _has_server_defaults
from .closeout_workflow import _settled

# Days before an advance payment guarantee expires when an unrecovered advance raises the alert.
ADVANCE_ALERT_DAYS = 28
# Certificates whose recovery counts.
RECOVERED_STATES = ('approved', 'invoiced')
CASH_STATES = [('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved'), ('invoiced', 'Invoice created'),
               ('cancelled', 'Cancelled')]
BALANCE_STATUS = [('not_approved', 'Advance not received yet'), ('recovered', 'Recovered'), ('unguarded', 'No live guarantee'),
                  ('expiring', 'Guarantee expires within 28 days'), ('short', 'Guarantee below the outstanding advance'),
                  ('covered', 'Covered'), ('unlinked', 'Guarantee names no advance')]


class ProjectContractAdvance(models.Model):
    _inherit = 'jakh.project.contract'

    recovery_start_percent = fields.Float(
        string='Recovery starts at (%)', default=0, groups=FINANCIAL, digits=(5, 2),
        help='Advance recovery starts once the certified gross passes this share of the original contract value; only the '
             'part above it bears the recovery rate. 0: from the first certificate.')
    recovery_complete_percent = fields.Float(
        string='Recovered in full by (%)', default=0, groups=FINANCIAL, digits=(5, 2),
        help='The certificate that takes the certified gross to this share of the original contract value recovers what is '
             'left of the advance, as far as its period gross allows. 0: recovery runs at its rate until the advance is '
             'recovered.')

    @api.constrains('recovery_start_percent', 'recovery_complete_percent')
    def _check_recovery_thresholds(self):
        for contract in self:
            start, end = contract.recovery_start_percent, contract.recovery_complete_percent
            if not (0 <= start < 100 and 0 <= end <= 100):
                raise ValidationError(self.env._('Advance recovery thresholds are percentages of the original contract value, from 0 to 100.'))
            if end and end <= start:
                raise ValidationError(self.env._('Advance recovery must end above the point where it starts.'))

    def action_activate(self):
        require_role(self.env, ['group_manager', 'group_finance'])
        for contract in self:
            if contract.recovery_complete_percent and (not contract.advance_account_id or contract.advance_cap <= 0):
                raise UserError(self.env._('Configure the advance control account and approved recovery ceiling.'))
            if contract.recovery_start_percent and not (contract.recovery_percent or contract.recovery_complete_percent):
                raise UserError(self.env._('Give the advance recovery rate, or the point by which the advance is recovered in full.'))
        return super().action_activate()

    def _jakh_recovery_terms(self):
        """The recovery thresholds services.certificate_amounts applies to this contract's certificates."""
        self.ensure_one()
        contract = self.sudo()
        return {'contract_value': contract.original_contract_value, 'recovery_start_percent': contract.recovery_start_percent,
                'recovery_complete_percent': contract.recovery_complete_percent}

    def _jakh_advance_allocation(self):
        """What the contract's certificates recovered, shared over its advances oldest first: {advance id: recovered}."""
        self.ensure_one()
        contract = self.sudo()
        left = sum(self.env['jakh.payment.certificate'].sudo().search([
            ('contract_id', '=', contract.id), ('state', 'in', RECOVERED_STATES)]).mapped('recovery_amount'))
        shares = {}
        advances = contract.cash_document_ids.filtered(
            lambda row: row.kind == 'advance' and row.state == 'invoiced' and _settled(row.invoice_id))
        for document in advances.sorted(lambda row: (row.date, row.id)):
            shares[document.id] = min(document.amount, max(left, 0.0))
            left -= shares[document.id]
        return shares


class ContractCashDocumentAdvance(models.Model):
    _inherit = 'jakh.contract.cash.document'

    recovered_amount = fields.Monetary(string='Recovered by certificates', compute='_compute_recovery', groups=FINANCIAL,
                                       help='What approved certificates recovered from this advance: their recovery is shared over '
                                            'the contract\'s advances, oldest first.')
    outstanding_amount = fields.Monetary(string='Not yet recovered', compute='_compute_recovery', groups=FINANCIAL,
                                         help='The advance less what certificates recovered from it.')
    guarantee_ids = fields.Many2many('jakh.bank.guarantee', string='Advance payment guarantees', compute='_compute_guarantees')

    def _compute_recovery(self):
        for row in self:
            document = row.sudo()
            if document.kind != 'advance' or document.state != 'invoiced' or not _settled(document.invoice_id):
                row.recovered_amount = row.outstanding_amount = 0.0
                continue
            recovered = document.contract_id._jakh_advance_allocation().get(document.id, 0.0) if document.contract_id else 0.0
            row.recovered_amount = recovered
            row.outstanding_amount = document.amount - recovered

    def _compute_guarantees(self):
        Guarantee = self.env['jakh.bank.guarantee']
        for row in self:
            row.guarantee_ids = Guarantee.search([('cash_document_id', '=', row.id)]) if row.id else Guarantee


class BankGuaranteeAdvance(models.Model):
    _inherit = 'jakh.bank.guarantee'

    cash_document_id = fields.Many2one(
        'jakh.contract.cash.document', string='Advance payment', check_company=True, ondelete='restrict', index='btree_not_null',
        tracking=True, copy=False, domain="[('kind', '=', 'advance'), ('contract_id', '=', contract_id), ('state', '!=', 'cancelled')]",
        help='The advance this guarantee secures. Its advance not yet recovered is what the guarantee may be reduced to. Finance '
             'or a Director links it.')
    advance_outstanding = fields.Monetary(
        string='Advance not yet recovered', compute='_compute_advance_balance', groups=FINANCIAL,
        help='The secured advance less what certificates recovered from it: what the guarantee may be reduced to. A guarantee '
             'that names no advance counts the contract\'s advances together.')
    advance_reducible_by = fields.Monetary(
        string='Combined guarantee cover can be reduced by', compute='_compute_advance_balance', groups=FINANCIAL,
        help='The guarantee amount above the advance not yet recovered.')
    advance_unrecovered = fields.Boolean(string='Advance not fully recovered', compute='_compute_advance_balance',
                                         search='_search_advance_unrecovered')
    advance_alerted = fields.Boolean(string='Alerted before expiry', readonly=True, copy=False)
    _server_fields = BaseGuarantee._server_fields | {'advance_alerted'}
    # Linking a live guarantee to the advance it secures does not change its terms.
    _live_fields = BaseGuarantee._live_fields | {'cash_document_id'}

    def _jakh_secured_advances(self):
        """The advances the guarantee secures: the one it names, else its contract's."""
        self.ensure_one()
        guarantee = self.sudo()
        if guarantee.kind != 'advance' or guarantee.direction != 'issued':
            return guarantee.cash_document_id.browse()
        if guarantee.cash_document_id and guarantee.cash_document_id.state != 'cancelled':
            return guarantee.cash_document_id.filtered(lambda row: row.state == 'invoiced' and _settled(row.invoice_id))
        return guarantee.contract_id.cash_document_ids.filtered(
            lambda row: row.kind == 'advance' and row.state == 'invoiced' and _settled(row.invoice_id))

    @api.depends('kind', 'direction', 'cash_document_id', 'contract_id', 'amount')
    def _compute_advance_balance(self):
        for row in self:
            guarantee = row.sudo()
            advances = row._jakh_secured_advances().filtered(
                lambda document: document.state == 'invoiced' and _settled(document.invoice_id))
            outstanding = sum(advances.mapped('outstanding_amount'))
            row.advance_outstanding = outstanding
            cover = self.sudo().search([
                ('cash_document_id', '=', guarantee.cash_document_id.id), ('kind', '=', 'advance'),
                ('direction', '=', 'issued'), ('state', '=', 'active')]) if guarantee.cash_document_id and guarantee.cash_document_id.state != 'cancelled' else guarantee
            row.advance_reducible_by = (max(sum(cover.mapped('amount')) - outstanding, 0.0)
                                        if advances and guarantee.cash_document_id and guarantee.cash_document_id.state != 'cancelled' else 0.0)
            row.advance_unrecovered = bool(advances) and guarantee.currency_id.compare_amounts(outstanding, 0.0) > 0

    def _search_advance_unrecovered(self, operator, value):
        candidates = self.sudo().search([('kind', '=', 'advance'), ('direction', '=', 'issued')])
        unrecovered = candidates.filtered('advance_unrecovered').ids
        if operator in ('in', 'not in'):
            wanted = True in value
            positive = wanted if operator == 'in' else not wanted
        else:
            positive = bool(value) if operator == '=' else not bool(value)
        return [('id', 'in' if positive else 'not in', unrecovered)]

    @api.constrains('cash_document_id', 'kind', 'direction', 'contract_id')
    def _check_advance_document(self):
        for row in self.sudo():
            document = row.cash_document_id
            if not document:
                continue
            if row.kind != 'advance' or row.direction != 'issued':
                raise ValidationError(self.env._('Only an advance payment guarantee issued for us secures an advance.'))
            if document.kind != 'advance' or document.contract_id != row.contract_id:
                raise ValidationError(self.env._('Link the guarantee to an advance of its own client contract.'))

    @api.model_create_multi
    def create(self, values_list):
        if _has_server_defaults(self.env, self._server_fields):
            raise AccessError(self.env._('Guarantee status is assigned by its actions.'))
        if any(values.get('cash_document_id', self.env.context.get('default_cash_document_id')) for values in values_list):
            require_role(self.env, ['group_manager', 'group_finance'])
        rows = super().create(values_list)
        for row in rows.filtered('cash_document_id'):
            self.env['jakh.audit.event']._append(row.company_id, 'guarantee.advance_linked', row,
                                                {'cash_document_id': row.cash_document_id.id})
        return rows

    def write(self, values):
        transition = self.env.context.get('_jakh_guarantee_transition') is _GUARANTEE_TRANSITION
        if 'cash_document_id' in values and not transition:
            require_role(self.env, ['group_manager', 'group_finance'])
        result = super().write(values)
        if transition:
            return result
        if 'cash_document_id' in values:
            for row in self:
                self.env['jakh.audit.event']._append(row.company_id, 'guarantee.advance_linked', row,
                                                    {'cash_document_id': row.cash_document_id.id})
        if 'expiry_date' in values:
            # An extended guarantee is checked again against its advance.
            self.filtered(lambda row: row.state == 'active' and row.advance_alerted)._transition(advance_alerted=False)
        return result

    @api.model
    def _cron_expiry(self):
        result = super()._cron_expiry()
        self._jakh_alert_unrecovered_advances()
        return result

    @api.model
    def _jakh_alert_unrecovered_advances(self):
        """28 days before a live advance payment guarantee expires while its advance is not fully recovered, ask its
        responsible person to have it extended: a to-do and a note, once per expiry date. Percentages only."""
        today = fields.Date.context_today(self)
        due = self.search([('kind', '=', 'advance'), ('direction', '=', 'issued'), ('state', '=', 'active'),
                           ('advance_alerted', '=', False), ('expiry_date', '<=', today + relativedelta(days=ADVANCE_ALERT_DAYS))])
        for row in due:
            guarantee = row.sudo()
            if not guarantee.advance_unrecovered:
                continue
            advance = sum(row._jakh_secured_advances().mapped('amount'))
            percent = round(100 * guarantee.advance_outstanding / advance) if advance else 100
            message = self.env._('Advance payment guarantee %(name)s expires on %(date)s while %(percent)s%% of its advance is not '
                                 'recovered yet: ask the bank to extend it.', name=row.name, date=row.expiry_date, percent=percent)
            row.activity_schedule('mail.mail_activity_data_todo', date_deadline=row.expiry_date, user_id=row.responsible_id.id,
                                  summary=message)
            row.message_post(body=message)
            row._transition(advance_alerted=True)
        return True


class DataQualityIssue(models.Model):
    _inherit = 'jakh.data.quality.issue'
    _depends = {
        'jakh.bank.guarantee': ['kind', 'direction', 'state', 'cash_document_id', 'company_id', 'project_id', 'issue_date', 'name',
                                'amount'],
        'jakh.contract.cash.document': ['state'],
    }

    kind = fields.Selection(selection_add=[('advance_guarantee_unlinked', 'Advance payment guarantee that names no advance')])

    @api.model
    def _jakh_quality_queries(self):
        # Plan M5: a live advance payment guarantee names the advance it secures, so it can be reduced as that advance
        # is recovered.
        return super()._jakh_quality_queries() + [
            SQL("""SELECT guarantee.id::bigint * 100 + 8, 'advance_guarantee_unlinked', guarantee.company_id, guarantee.project_id,
                          NULL::integer, guarantee.issue_date, guarantee.name::varchar, 'jakh.bank.guarantee'::varchar, guarantee.id,
                          guarantee.amount
                     FROM jakh_bank_guarantee guarantee
                    WHERE guarantee.kind = 'advance' AND guarantee.direction = 'issued' AND guarantee.state = 'active'
                      AND guarantee.contract_id IS NOT NULL
                      AND (guarantee.cash_document_id IS NULL OR EXISTS (
                          SELECT 1 FROM jakh_contract_cash_document doc
                           WHERE doc.id = guarantee.cash_document_id AND doc.state = 'cancelled'))"""),
        ]


class AdvanceRecovery(models.Model):
    _name = 'jakh.advance.recovery'
    _description = 'Advance recovery and guarantee balance'
    _auto = False
    _order = 'date desc, id desc'
    _rec_name = 'contract_id'
    _depends = {
        'jakh.contract.cash.document': ['contract_id', 'project_id', 'company_id', 'partner_id', 'kind', 'date', 'amount', 'state',
                                        'invoice_id'],
        'jakh.payment.certificate': ['contract_id', 'state', 'recovery_amount'],
        'jakh.bank.guarantee': ['kind', 'direction', 'state', 'amount', 'issue_date', 'expiry_date', 'cash_document_id', 'contract_id',
                                'company_id', 'project_id'],
        'jakh.project.contract': ['partner_id'],
        'account.move': ['state', 'payment_state', 'amount_residual', 'amount_total', 'reversed_entry_id'],
        'account.move.line': ['move_id', 'account_id', 'reconciled'],
        'account.account': ['account_type'],
    }

    line = fields.Selection([('advance', 'Advance'), ('unlinked', 'Guarantee naming no advance')], string='Row', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    contract_id = fields.Many2one('jakh.project.contract', string='Client contract', readonly=True)
    partner_id = fields.Many2one('res.partner', string='Client', readonly=True)
    cash_document_id = fields.Many2one('jakh.contract.cash.document', string='Advance payment', readonly=True)
    date = fields.Date(string='Date', readonly=True)
    advance_state = fields.Selection(CASH_STATES, string='Advance status', readonly=True)
    paid = fields.Boolean(string='Paid by the client', readonly=True)
    advance = fields.Monetary(string='Advance', readonly=True, groups=FINANCIAL)
    recovered = fields.Monetary(string='Recovered', readonly=True, groups=FINANCIAL,
                                help='Recovered by approved certificates, shared over the contract\'s advances oldest first.')
    outstanding = fields.Monetary(string='Not yet recovered', readonly=True, groups=FINANCIAL)
    recovered_percent = fields.Float(string='Recovered (%)', readonly=True, aggregator=False, digits=(16, 2))
    guarantee_id = fields.Many2one('jakh.bank.guarantee', string='Guarantee', readonly=True,
                                   help='The live guarantee that expires first.')
    guarantee_count = fields.Integer(string='Live guarantees', readonly=True)
    guarantee_amount = fields.Monetary(string='Guarantee cover', readonly=True, groups=FINANCIAL,
                                       help='Live advance payment guarantees that secure the advance.')
    expiry_date = fields.Date(string='Guarantee expires', readonly=True, help='The first expiry of its live guarantees.')
    reducible_by = fields.Monetary(string='Guarantee can be reduced by', readonly=True, groups=FINANCIAL,
                                   help='Guarantee cover above the advance not yet recovered.')
    status = fields.Selection(BALANCE_STATUS, string='Status', readonly=True)

    @property
    def _table_sql(self):
        alert_day = fields.Date.context_today(self) + relativedelta(days=ADVANCE_ALERT_DAYS)
        return SQL("""(
            WITH paid_invoices AS (
                SELECT invoice.id FROM account_move invoice
                 WHERE invoice.state = 'posted' AND invoice.amount_residual = 0
                   AND NOT EXISTS (SELECT 1 FROM account_move reversal
                                    WHERE reversal.reversed_entry_id = invoice.id AND reversal.state = 'posted')
                   AND (invoice.amount_total = 0 OR (
                       EXISTS (SELECT 1 FROM account_move_line line JOIN account_account account ON account.id = line.account_id
                                WHERE line.move_id = invoice.id AND account.account_type = 'asset_receivable')
                       AND NOT EXISTS (SELECT 1 FROM account_move_line line JOIN account_account account ON account.id = line.account_id
                                        WHERE line.move_id = invoice.id AND account.account_type = 'asset_receivable'
                                          AND NOT COALESCE(line.reconciled, FALSE))))
            ), recovered AS (
                SELECT contract_id, SUM(COALESCE(recovery_amount, 0)) AS amount
                  FROM jakh_payment_certificate
                 WHERE state IN %(recovered_states)s
                 GROUP BY contract_id
            ), advances AS (
                -- Recovery is shared over a contract's advances oldest first: what earlier advances took comes first.
                SELECT doc.id, doc.company_id, doc.project_id, doc.contract_id, doc.partner_id, doc.date, doc.state, doc.amount,
                       doc.invoice_id,
                       COALESCE(SUM(CASE WHEN doc.state = 'invoiced' AND paid.id IS NOT NULL THEN doc.amount ELSE 0 END) OVER (
                           PARTITION BY doc.contract_id ORDER BY doc.date, doc.id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0)
                           AS before
                  FROM jakh_contract_cash_document doc
                  LEFT JOIN paid_invoices paid ON paid.id = doc.invoice_id
                 WHERE doc.kind = 'advance' AND doc.state != 'cancelled'
            ), cover AS (
                SELECT guarantee.cash_document_id, SUM(guarantee.amount) AS amount, COUNT(*) AS count,
                       MIN(guarantee.expiry_date) AS expiry, (ARRAY_AGG(guarantee.id ORDER BY guarantee.expiry_date, guarantee.id))[1] AS id
                  FROM jakh_bank_guarantee guarantee
                 WHERE guarantee.kind = 'advance' AND guarantee.direction = 'issued' AND guarantee.state = 'active'
                   AND guarantee.cash_document_id IS NOT NULL
                 GROUP BY guarantee.cash_document_id
            ), balances AS (
                SELECT adv.id, adv.company_id, adv.project_id, adv.contract_id, adv.partner_id, adv.date, adv.state, adv.amount,
                       (adv.state = 'invoiced' AND invoice.id IS NOT NULL) AS paid,
                       CASE WHEN adv.state = 'invoiced' AND invoice.id IS NOT NULL
                            THEN LEAST(adv.amount, GREATEST(0, COALESCE(rec.amount, 0) - adv.before)) ELSE 0 END AS recovered,
                       cover.amount AS cover, COALESCE(cover.count, 0) AS count, cover.expiry, cover.id AS guarantee_id
                  FROM advances adv
                  LEFT JOIN recovered rec ON rec.contract_id = adv.contract_id
                  LEFT JOIN paid_invoices invoice ON invoice.id = adv.invoice_id
                  LEFT JOIN cover ON cover.cash_document_id = adv.id
            )
            SELECT balances.id::bigint * 2 AS id, 'advance' AS line, balances.company_id, balances.project_id, balances.contract_id, balances.partner_id,
                   balances.id AS cash_document_id, balances.date, balances.state AS advance_state, balances.paid, balances.amount AS advance,
                   balances.recovered, CASE WHEN balances.paid THEN balances.amount - balances.recovered ELSE 0 END AS outstanding,
                   CASE WHEN balances.amount > 0 THEN ROUND(100 * balances.recovered / balances.amount, 2) ELSE 0 END AS recovered_percent,
                   balances.guarantee_id, balances.count AS guarantee_count, COALESCE(balances.cover, 0) AS guarantee_amount,
                   balances.expiry AS expiry_date, CASE WHEN balances.paid THEN GREATEST(COALESCE(balances.cover, 0) - (balances.amount - balances.recovered), 0) ELSE 0 END AS reducible_by,
                   CASE WHEN NOT balances.paid THEN 'not_approved'
                        WHEN balances.amount - balances.recovered <= 0 THEN 'recovered'
                        WHEN balances.guarantee_id IS NULL THEN 'unguarded'
                        WHEN balances.expiry <= %(alert_day)s THEN 'expiring'
                        WHEN balances.cover < balances.amount - balances.recovered THEN 'short'
                        ELSE 'covered' END AS status
              FROM balances
            UNION ALL
            SELECT guarantee.id::bigint * 2 + 1, 'unlinked', guarantee.company_id, guarantee.project_id, guarantee.contract_id,
                   contract.partner_id, NULL::integer, guarantee.issue_date, NULL, FALSE, 0, 0, 0, 0, guarantee.id, 1, guarantee.amount,
                   guarantee.expiry_date, 0, 'unlinked'
              FROM jakh_bank_guarantee guarantee
              JOIN jakh_project_contract contract ON contract.id = guarantee.contract_id
             WHERE guarantee.kind = 'advance' AND guarantee.direction = 'issued' AND guarantee.state = 'active'
               AND (guarantee.cash_document_id IS NULL OR EXISTS (SELECT 1 FROM jakh_contract_cash_document doc
                    WHERE doc.id = guarantee.cash_document_id AND doc.state = 'cancelled'))
        )""", recovered_states=RECOVERED_STATES, alert_day=alert_day, to_flush=flush_fields(self))
