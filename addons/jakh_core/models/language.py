"""Supported UI languages; locale metadata remains available to the framework."""
from odoo import api, fields, models
from odoo.exceptions import ValidationError


SUPPORTED_LANGUAGES = ('en_US', 'ar_001')

# English reads dates day/month/year, as UAE customers and the Arabic screens do (owner decision, 17 November
# 2026). The engine ships English with the US order and puts it back whenever the base data reloads, so JAKH
# sets it on install and on every jakh_core update, but only while it is still that US default: any other
# format an administrator chooses stays. It applies to English screens, date pickers, portal pages, PDFs and
# email dates alike; Excel exports keep real dates.
DAY_MONTH_YEAR = '%d/%m/%Y'
ENGINE_US_ORDER = '%m/%d/%Y'


class Language(models.Model):
    _inherit = 'res.lang'

    @api.constrains('active', 'code')
    def _check_jakh_supported_language(self):
        if any(language.active and language.code not in SUPPORTED_LANGUAGES for language in self):
            raise ValidationError(self.env._('JAKH ERP supports English and Arabic only.'))

    @api.model
    def _jakh_use_day_month_year(self):
        english = self.with_context(active_test=False).search([('code', '=', 'en_US')])
        if english.date_format == ENGINE_US_ORDER:
            english.date_format = DAY_MONTH_YEAR
        return True


class LanguageInstall(models.TransientModel):
    _inherit = 'base.language.install'

    lang_ids = fields.Many2many(domain=[('code', 'in', SUPPORTED_LANGUAGES)])
