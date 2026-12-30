"""A field that chooses from records the person may not read is shown, not offered."""
from odoo import models

# The engine answers for these from the public directory.
PUBLIC_STAND_IN = {'hr.employee'}


class IrUiView(models.Model):
    _inherit = 'ir.ui.view'

    def _postprocess_access_rights(self, tree):
        """Without this the person can click the field and gets an access error instead of a list.

        Required fields stay as they are: the role must be able to fill them in, see the access rules. The value
        is still sent, so what the ERP filled in by itself is kept.
        """
        fields = []
        for node in tree.xpath('//field[@model_access_rights]'):
            holder = next((above for above in node.iterancestors() if above.get('model_access_rights')), None)
            field = holder is not None and self.env[holder.get('model_access_rights')]._fields.get(node.get('name'))
            if field and not field.required and node.get('required') not in ('1', 'True', 'true'):
                fields.append((node, field.comodel_name))
        tree = super()._postprocess_access_rights(tree)
        for node, model_name in fields:
            if model_name not in PUBLIC_STAND_IN and not self.env[model_name].has_access('read'):
                node.set('readonly', 'True')
                node.set('force_save', 'True')
        return tree
