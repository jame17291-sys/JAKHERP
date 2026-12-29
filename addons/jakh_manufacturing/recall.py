"""Stop subsequent movements without rewriting historical inspection or accounting."""
from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only, require_role


class Release(models.Model):
    _inherit = 'jakh.fabrication.release'

    recalled = fields.Boolean(string='Recall hold', readonly=True, tracking=True, index=True)
    recalled_by = fields.Many2one('res.users', string='Hold raised by', readonly=True)
    recall_reference = fields.Char(string='Recall record', readonly=True, tracking=True)
    recall_log = fields.Json(readonly=True, copy=False)

    def _check_recall(self):
        self.ensure_one()
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality'])
        self.check_access('write')
        if self.company_id != self.env.company or self.state != 'released':
            raise UserError(_('Select a released batch in the active company.'))

    def action_recall(self):
        self._check_recall()
        wizard = self.env['jakh.fabrication.recall'].create({
            'release_id': self.id, 'lifting': self.recalled, 'sequence': len(self.recall_log or [])})
        return dict(type='ir.actions.act_window', res_model=wizard._name, res_id=wizard.id,
                    name=_('Review recall hold'), views=[(False, 'form')], target='new')


class Recall(models.TransientModel):
    _name = 'jakh.fabrication.recall'
    _description = 'Recall decision'

    release_id = fields.Many2one('jakh.fabrication.release', readonly=True, required=True)
    sequence = fields.Integer(readonly=True, required=True)
    lifting = fields.Boolean(readonly=True, string='Lift hold')
    reference = fields.Char(string='Decision reference')

    def action_apply(self):
        self.ensure_one()
        self.check_access('write')
        batch = self.release_id
        batch._check_recall()
        lock_records(batch, touch=True)
        batch._check_recall()
        history = batch.recall_log or []
        ref = (self.reference or '').strip()
        if self.sequence != len(history) or self.lifting != batch.recalled:
            raise UserError(_('The recall changed. Reopen the batch.'))
        if not ref or any(item['reference'].casefold() == ref.casefold() for item in history):
            raise UserError(_('Enter a new recall decision reference.'))
        if self.lifting:
            require_role(self.env, ['group_manager'])
            if self.env.user == batch.recalled_by:
                raise AccessError(_('Another quality manager must lift this hold.'))
        entry = dict(reference=ref, held=not self.lifting, user=self.env.uid,
                     at=fields.Datetime.to_string(fields.Datetime.now()))
        batch._set_change(dict(recalled=not self.lifting, recall_reference=ref,
                               recalled_by=False if self.lifting else self.env.uid,
                               recall_log=[*history, entry]))
        return dict(type='ir.actions.client', tag='reload')
