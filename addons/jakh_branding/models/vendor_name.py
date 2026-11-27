"""No vendor name in the data people read (owner decision, 15 November 2026: "I do not want Odoo anywhere").

Native data records keep their keys, workflows and licence identities; only the visible words change,
in every stored language, and only where the native words are still there (an administrator's own
wording is kept). Runs on every jakh_branding update (data/branding_defaults.xml), so a fresh customer
database and an upgraded one end up the same. Output rendered at send time (mail templates, the
assistant's messages) is branded separately in server_identity.py and assistant_identity.py.
"""
import json
import re

from odoo import api, models
from odoo.exceptions import RedirectWarning, UserError
from odoo.tools import SQL

# Whole phrases first, then Arabic forms with an attached preposition, then the bare name.
WORDS = (('Odoo S.A.', 'JAKH ERP'), ('أودو إس إيه.', 'JAKH ERP'),
         ('odoo@example.com', 'info@example.com'), ('example.odoo.com', 'example.com'),
         ('يدعوك للاتصال بأودو', 'يدعوك إلى JAKH ERP'),
         ('بأودو', 'بنظام JAKH ERP'), ('لأودو', 'لنظام JAKH ERP'), ('وأودو', 'ونظام JAKH ERP'),
         ('Odoo', 'JAKH ERP'), ('أودو', 'JAKH ERP'))
VENDOR_PATTERN = r'\mOdoo\M|أودو|odoo\.com'
VENDOR_TEXT = re.compile(r'Odoo|أودو|odoo@example\.com|example\.odoo\.com')
FIELD_TEXTS = ('string', 'help', 'placeholder')
# Licence names are legal identities: their labels are never reworded.
LICENCE_FIELDS = {'license'}
# Documentation links to the vendor's site become JAKH Help.
VENDOR_LINK = re.compile(r'https?://(?:www\.)?odoo\.com(?:/[^"\'<>\s]*)?')
HELP = '/jakh/help'
# Native data people read, by model and field: every record whose stored text (any language) names
# the vendor. Window-action help is the empty-list text; group names and comments show in Users and
# Preferences; mail subjects and the digest name reach recipients; digest tips go out in the digest.
FIELDS = (
    ('ir.actions.act_window', 'help'),
    ('ir.actions.report', 'name'),
    ('res.groups', 'name'),
    ('res.groups', 'comment'),
    ('mail.template', 'subject'),
    ('digest.digest', 'name'),
    ('digest.tip', 'name'),
    ('digest.tip', 'tip_description'),
)
# One template body: the lead-mining credits notice signed by the vendor (JAKH turns lead mining off).
TEMPLATE_BODIES = ('crm_iap_mine.lead_generation_no_credits',)
# The weekly publisher job contacts the vendor and posts any message it returns in the employees'
# channel; it has no other use in this product. Its record is "no update" in mail, so it is switched
# off here rather than in a data file.
VENDOR_JOBS = ('mail.ir_cron_module_update_notification',)
# JAKH's own install-once preset texts (data noupdate): exact earlier wording -> current wording.
PRESET_WORDING = {
    'jakh_core.access_preset_hr_manager': (
        ('Upstream Odoo also makes HR officers Maintenance equipment managers',
         'These native rights also make HR officers Maintenance equipment managers'),
        ('ويمنح Odoo الأصلي مسؤولي الموارد البشرية أيضاً', 'وتمنح هذه الصلاحيات الأصلية مسؤولي الموارد البشرية أيضاً'),
    ),
    'jakh_resources.access_preset_fleet_coordinator': (
        ('which upstream Odoo pairs with Maintenance equipment manager rights',
         'which come with Maintenance equipment manager rights'),
        ('التي يقرنها Odoo الأصلي بصلاحيات', 'المقترنة بصلاحيات'),
    ),
}


def without_vendor(text):
    """The text with the vendor's name and site links replaced; idempotent."""
    if not text:
        return text
    for old, new in WORDS:
        text = text.replace(old, new)
    return VENDOR_LINK.sub(HELP, text)


def reworded(text, pairs):
    if not text:
        return text
    for old, new in pairs:
        text = text.replace(old, new)
    return text


class VendorName(models.AbstractModel):
    _name = 'jakh.vendor.name'
    _description = 'Vendor name removed from native data people read'

    @api.model
    def _jakh_rewrite(self, record, field, change):
        """Apply change to each stored language of one field, exactly; True when something changed."""
        if not record or field not in record._fields:
            return False
        column = record._fields[field]
        if not column.store or column.type not in ('char', 'text', 'html'):
            return False
        self.env.flush_all()
        self.env.cr.execute(SQL('SELECT %s FROM %s WHERE id = %s', SQL.identifier(field), SQL.identifier(record._table), record.id))
        value = self.env.cr.fetchone()[0]
        if isinstance(value, dict):
            new = {lang: change(text) for lang, text in value.items()}
            if new == value:
                return False
            self.env.cr.execute(SQL('UPDATE %s SET %s = %s::jsonb WHERE id = %s', SQL.identifier(record._table),
                                    SQL.identifier(field), json.dumps(new), record.id))
        else:
            new = change(value)
            if new == value:
                return False
            self.env.cr.execute(SQL('UPDATE %s SET %s = %s WHERE id = %s', SQL.identifier(record._table),
                                    SQL.identifier(field), new, record.id))
        record.invalidate_recordset([field])
        record.modified([field])
        return True

    @api.model
    def _jakh_naming(self, model, field):
        """Records of this model whose stored field names the vendor in any language."""
        if model not in self.env or field not in self.env[model]._fields or not self.env[model]._fields[field].store:
            return self.env['ir.ui.menu'].browse()
        Model = self.env[model].sudo().with_context(active_test=False)
        self.env.flush_all()
        self.env.cr.execute(SQL('SELECT id FROM %s WHERE %s::text ~ %s ORDER BY id', SQL.identifier(Model._table),
                                SQL.identifier(field), VENDOR_PATTERN))
        return Model.browse([row[0] for row in self.env.cr.fetchall()])

    @api.model
    def _jakh_remove(self):
        """Called on every jakh_branding update; returns how many fields changed."""
        changed = 0
        for model, field in FIELDS:
            for record in self._jakh_naming(model, field):
                changed += self._jakh_rewrite(record, field, without_vendor)
        for xmlid in TEMPLATE_BODIES:
            changed += self._jakh_rewrite(self.env.ref(xmlid, raise_if_not_found=False), 'body_html', without_vendor)
        for xmlid in VENDOR_JOBS:
            job = self.env.ref(xmlid, raise_if_not_found=False)
            if job and job.active:
                job.sudo().active = False
                changed += 1
        if 'jakh.access.preset' in self.env:
            for xmlid, pairs in PRESET_WORDING.items():
                preset = self.env.ref(xmlid, raise_if_not_found=False)
                changed += self._jakh_rewrite(preset, 'description', lambda text, pairs=pairs: reworded(text, pairs))
        return changed


def brand_error(error):
    """The same exception, with the vendor's name out of its message (type, traceback and other
    arguments unchanged). Used for messages people read in error dialogs."""
    if error.args and isinstance(error.args[0], str):
        message = without_vendor(error.args[0])
        if message != error.args[0]:
            error.args = (message, *error.args[1:])
    return error


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _dispatch(cls, endpoint):
        """Every request's user-facing error (UserError and its kinds, RedirectWarning) reaches its
        dialog without the vendor's name; the native error handling is unchanged."""
        try:
            return super()._dispatch(endpoint)
        except (UserError, RedirectWarning) as error:
            raise brand_error(error)


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        """Every field's label, help, placeholder and option labels, as the screens read them, without
        the vendor's name (any language). The returned descriptions are copied, never changed in place."""
        result = super().fields_get(allfields=allfields, attributes=attributes)
        changed = {}
        for name, description in result.items():
            if name in LICENCE_FIELDS:
                continue
            fixed = None
            for key in FIELD_TEXTS:
                text = description.get(key)
                if isinstance(text, str) and VENDOR_TEXT.search(text):
                    fixed = fixed or dict(description)
                    fixed[key] = without_vendor(text)
            options = description.get('selection')
            if isinstance(options, (list, tuple)) and any(
                    isinstance(option, (list, tuple)) and len(option) == 2 and isinstance(option[1], str)
                    and VENDOR_TEXT.search(option[1]) for option in options):
                fixed = fixed or dict(description)
                fixed['selection'] = [(option[0], without_vendor(option[1])) if isinstance(option, (list, tuple)) and len(option) == 2
                                      and isinstance(option[1], str) else option for option in options]
            if fixed:
                changed[name] = fixed
        return {**result, **changed} if changed else result
