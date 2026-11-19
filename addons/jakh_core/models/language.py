"""Supported UI languages; locale metadata remains available to the framework."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.orm.models import NO_ACCESS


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


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def check_field_access(self, field, operation):
        # R44 fix (18 November 2026): an Arabic screen showed the engine's refusal to read or change a field in English
        # ("You do not have enough rights to access the field ..."). The engine's catalogue has no Arabic for it and the
        # engine reads only its own catalogue, so JAKH words the same message from its catalogue for other languages.
        # The check is the engine's, unchanged; English keeps the engine's own text.
        try:
            return super().check_field_access(field, operation)
        except AccessError as error:
            if (self.env.lang or 'en_US') == 'en_US':
                raise
            raise AccessError(self._jakh_field_access_message(field, operation)) from error

    @api.model
    def _jakh_field_access_message(self, field, operation):
        """The engine's field access message (orm check_field_access), word for word, from JAKH's catalogue."""
        operations = {'read': self.env._('read'), 'write': self.env._('write')}
        message = self.env._(
            "You do not have enough rights to access the field \"%(field)s\""
            " on %(document_kind)s (%(document_model)s). "
            "Please contact your system administrator."
            "\n\nOperation: %(operation)s",
            field=field.name,
            document_kind=self.env['ir.model']._get(self._name).name,
            document_model=self._name,
            operation=operations.get(operation, operation),
        )
        if self.env.user._has_group('base.group_no_one'):
            if field.groups == NO_ACCESS:
                allowed = self.env._("always forbidden")
            elif not field.groups:
                allowed = self.env._("custom field access rules")
            else:
                groups = self.env['res.groups'].union(*(self.env.ref(name) for name in field.groups.split(','))).sorted('id')
                allowed = self.env._("allowed for groups %s", ', '.join(repr(group.display_name) for group in groups))
            message += self.env._("\nUser: %(user)s\nGroups: %(allowed_groups_msg)s", user=self.env.uid, allowed_groups_msg=allowed)
        return message
