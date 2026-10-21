from odoo import api, models


class Module(models.Model):
    _inherit = 'ir.module.module'

    @api.model
    def _load_module_terms(self, modules, langs, overwrite=False):
        # This addon translates presets of jakh_core's catalog: the HR presets it
        # enables and the plant preset it adds. Load its terms after jakh_core's,
        # so a core-only load never leaves the plant preset untranslated or
        # restores the old "unavailable" HR descriptions.
        modules = list(modules)
        if 'jakh_core' in modules and 'jakh_resources' not in modules:
            modules.append('jakh_resources')
        return super()._load_module_terms(modules, langs, overwrite)
