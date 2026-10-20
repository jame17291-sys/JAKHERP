"""Managed draft invoice capabilities: no posting, payments or reconciliation."""
from odoo import api, models
from odoo.fields import Domain
from odoo.exceptions import AccessError


def _clerk_types(env):
    user = env.user
    ap = user.has_group('jakh_core.group_ap_clerk')
    ar = user.has_group('jakh_core.group_ar_clerk')
    if ap and ar:
        raise AccessError(env._('Do not combine accounts payable and receivable clerk capabilities.'))
    scope = user.jakh_finance_scope if user.jakh_access_managed else 'all'
    if ap or scope == 'payable':
        return ('in_invoice', 'in_refund', 'in_receipt')
    if ar or scope == 'receivable':
        return ('out_invoice', 'out_refund', 'out_receipt')
    return ()


def _draft_moves(moves):
    allowed = _clerk_types(moves.env)
    if allowed and any(move.state != 'draft' or move.move_type not in allowed for move in moves):
        raise AccessError(moves.env._('AP and AR clerks may change only draft invoices in their assigned document scope.'))


def _deny_settlement(env):
    if _clerk_types(env):
        raise AccessError(env._('AP and AR clerks cannot post invoices, process payments or reconcile journal items.'))


class DraftClerkMove(models.Model):
    _inherit = 'account.move'

    @api.model_create_multi
    def create(self, vals_list):
        allowed = _clerk_types(self.env)
        if allowed:
            defaults = self.default_get(['state', 'move_type'])
            if any(vals.get('state', defaults.get('state', 'draft')) != 'draft' or vals.get('move_type', defaults.get('move_type', 'entry')) not in allowed for vals in vals_list):
                raise AccessError(self.env._('Create a draft invoice within the assigned AP or AR scope.'))
        records = super().create(vals_list)
        _draft_moves(records)
        return records

    def write(self, vals):
        allowed = _clerk_types(self.env)
        if allowed:
            _draft_moves(self)
            if vals.get('state', 'draft') != 'draft' or ('move_type' in vals and vals['move_type'] not in allowed):
                raise AccessError(self.env._('AP and AR clerks cannot change invoice workflow state or document scope.'))
        return super().write(vals)

    def unlink(self):
        _draft_moves(self)
        return super().unlink()

    def _post(self, soft=True):
        _deny_settlement(self.env)
        return super()._post(soft=soft)


class DraftClerkMoveLine(models.Model):
    _inherit = 'account.move.line'

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        _draft_moves(records.move_id)
        return records

    def write(self, vals):
        _draft_moves(self.move_id)
        if vals.get('move_id'):
            target = self.env['account.move'].browse(vals['move_id'])
            target.check_access('write')
            _draft_moves(target)
        return super().write(vals)

    def unlink(self):
        _draft_moves(self.move_id)
        return super().unlink()


class DraftClerkPayment(models.Model):
    _inherit = 'account.payment'

    @api.model_create_multi
    def create(self, vals_list):
        _deny_settlement(self.env)
        return super().create(vals_list)

    def write(self, vals):
        if self:
            _deny_settlement(self.env)
        return super().write(vals)

    def unlink(self):
        if self:
            _deny_settlement(self.env)
        return super().unlink()

    def action_post(self):
        _deny_settlement(self.env)
        return super().action_post()


class DraftClerkPartialReconcile(models.Model):
    _inherit = 'account.partial.reconcile'

    @api.model_create_multi
    def create(self, vals_list):
        _deny_settlement(self.env)
        return super().create(vals_list)

    def write(self, vals):
        if self:
            _deny_settlement(self.env)
        return super().write(vals)

    def unlink(self):
        if self:
            _deny_settlement(self.env)
        return super().unlink()


class DraftClerkFullReconcile(models.Model):
    _inherit = 'account.full.reconcile'

    @api.model_create_multi
    def create(self, vals_list):
        _deny_settlement(self.env)
        return super().create(vals_list)

    def write(self, vals):
        if self:
            _deny_settlement(self.env)
        return super().write(vals)

    def unlink(self):
        if self:
            _deny_settlement(self.env)
        return super().unlink()


# Fixed security predicates only. These internal relational operators compare
# source project IDs; they do not grant purchase/accounting/model permissions.
# Explicit nullable guards preserve ordinary unlinked native stock work.
def _optional_stock_relation(field, subdomain):
    return Domain(field, '=', False) | Domain(field, 'any!', subdomain)


def _stock_picking_project_scope(project_ids):
    allowed = Domain('project_id', 'in', project_ids)
    materials = (_optional_stock_relation('jakh_material_request_id', allowed)
        & _optional_stock_relation('jakh_material_return_id', allowed))
    # Test EVERY source move. A consolidated receipt cannot hide an excluded
    # project behind the first order exposed by native picking.purchase_id.
    excluded_purchase_source = Domain('purchase_line_id', 'any!',
        Domain('order_id', 'any!', Domain('jakh_request_id', 'any!', ~allowed)))
    return materials & Domain('move_ids', 'not any!', excluded_purchase_source)


def _stock_move_project_scope(project_ids):
    allowed = Domain('project_id', 'in', project_ids)
    return (_optional_stock_relation('jakh_material_request_id', allowed)
        & _optional_stock_relation('jakh_material_return_id', allowed)
        & _optional_stock_relation('picking_id', _stock_picking_project_scope(project_ids))
        & _optional_stock_relation('purchase_line_id',
            _optional_stock_relation('order_id',
                _optional_stock_relation('jakh_request_id', allowed))))


class StockProjectScopeUser(models.Model):
    _inherit = 'res.users'

    def _jakh_stock_scope_project_ids(self):
        self.ensure_one()
        if self.id != self.env.uid:
            raise AccessError(self.env._('Access scope belongs to the current user.'))
        if self.jakh_access_managed and self.jakh_project_scope == 'assigned':
            return self.jakh_allowed_project_ids.ids
        return None

    def _jakh_stock_picking_project_scope(self):
        project_ids = self._jakh_stock_scope_project_ids()
        return _stock_picking_project_scope(project_ids) if project_ids is not None else Domain.TRUE

    def _jakh_stock_move_project_scope(self):
        project_ids = self._jakh_stock_scope_project_ids()
        return _stock_move_project_scope(project_ids) if project_ids is not None else Domain.TRUE
