"""Brand future system output while retaining native records and workflows."""
import re

from markupsafe import Markup, escape

from odoo import api, models
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from odoo.tools.translate import get_translation


INITIAL_ASSISTANT_COPY = "Odoo's Discuss application helps employees collaborate efficiently. I'm here to help you explore its features."
TOTP_SUBJECTS = {
    'Invitation to activate two-factor authentication on your Odoo account',
    'دعوة لتفعيل المصادقة ثنائية العوامل في حساب أودو الخاص بك',
}
CALENDAR_TEMPLATES = {
    'calendar.calendar_template_meeting_invitation',
    'calendar.calendar_template_meeting_changedate',
    'calendar.calendar_template_meeting_reminder',
    'calendar.calendar_template_meeting_update',
}
ACCOUNT_TEMPLATES = {
    'account.mail_template_einvoice_notification',
    'account.mail_template_invoice_subscriber',
}
LOCAL_CALL_CONDITIONS = (
    'object.get_base_url() in object.event_id.videocall_location',
    "object.event_id.videocall_source == 'discuss'",
    "object.videocall_source == 'discuss'",
)
VENDOR_MAIL_LOGO = re.compile(
    r'<img\b(?=[^>]*\bsrc\s*=\s*([\"\'])/web/static/img/logo_inverse_white_206px\.png\1)[^>]*>',
    re.IGNORECASE,
)
GATEWAY_HELP_SOURCE = '''
            <p class="o_view_nocontent_smiling_face">
                Add addresses to the Allowed List
            </p><p>
                To protect you from spam and reply loops, Odoo automatically blocks emails
                coming to your gateway past a threshold of <b>%(threshold)i</b> emails every <b>%(minutes)i</b>
                minutes. If there are some addresses from which you need to receive very frequent
                updates, you can however add them below and Odoo will let them go through.
            </p>'''


def _brand_known_error(error, expected_type, env, module, native_source, replacement, arguments=()):
    """Keep the same exception, its type, traceback, cause and action args."""
    if (type(error) is expected_type and error.args and
            error.args[0] == get_translation(module, env.lang or 'en_US', native_source, arguments)):
        error.args = (replacement, *error.args[1:])


def _brand_mail_source(template_ids, source, _):
    """Change trusted static source before customer values are interpolated."""
    if not isinstance(source, str):
        return source
    result = source
    if 'auth_totp_mail.mail_template_totp_invite' in template_ids and source in TOTP_SUBJECTS:
        return _('Invitation to activate two-factor authentication on your JAKH ERP account')
    if template_ids & CALENDAR_TEMPLATES:
        for condition in LOCAL_CALL_CONDITIONS:
            original = f'<t t-if="{condition}">Odoo Discuss</t>'
            branded = f'<t t-if="{condition}">{escape(_("JAKH ERP meeting"))}</t>'
            result = result.replace(original, branded)
    if template_ids & ACCOUNT_TEMPLATES and VENDOR_MAIL_LOGO.search(result):
        result = VENDOR_MAIL_LOGO.sub('<span style="font-weight:700;color:#FFFFFF;">JAKH ERP</span>', result)
        # These are native header colors in these two templates only. Custom
        # logo sources do not enter this branch.
        for original, branded in {
            '#875A7B': '#146E65', '#714B67': '#10584F',
            '#8a6381': '#146E65', '#bfa8c2': '#64C6BB',
            '#f7f4f8': '#F6F8F7', '#2c2431': '#20333B',
        }.items():
            result = result.replace(original, branded)
    if result == source:
        return source
    return Markup(result) if isinstance(source, Markup) else result


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _init_odoobot(self):
        # Native initialization still creates the chat, posts once and updates
        # onboarding state. The context applies only while that method runs.
        channel = super(ResUsers, self.with_context(_jakh_native_assistant_init=True))._init_odoobot()
        return channel.with_context(self.env.context)

    @api.ondelete(at_uninstall=True)
    def _unlink_except_master_data(self):
        try:
            return super()._unlink_except_master_data()
        except UserError as error:
            _brand_known_error(error, UserError, self.env, 'base',
                               'You can not remove the admin user as it is used internally for resources created by Odoo (updates, module installation, ...)',
                               self.env._('You cannot remove the admin user because it is used internally for resources created by JAKH ERP (updates, module installation, ...).'))
            raise


class DiscussChannel(models.Model):
    _inherit = 'discuss.channel'

    def message_post(self, *, body='', **kwargs):
        if (self.env.context.get('_jakh_native_assistant_init') and
                kwargs.get('author_id') == self.env.ref('base.partner_root').id):
            lang = self.env.lang or 'en_US'
            native = lambda source: get_translation('mail_bot', lang, source, ())
            expected = Markup('%s<br/>%s<br/><b>%s</b>') % (
                native('Hello 👋'), native(INITIAL_ASSISTANT_COPY),
                native('Go ahead - Try sending me an emoji 😊'),
            )
            if body == expected:
                body = Markup('%s<br/>%s<br/><b>%s</b>') % (
                    native('Hello 👋'),
                    self.env._("JAKH ERP messaging helps employees collaborate efficiently. I'm here to help you explore its features."),
                    native('Go ahead - Try sending me an emoji 😊'),
                )
        return super().message_post(body=body, **kwargs)


class MailTemplate(models.Model):
    _inherit = 'mail.template'

    @api.model
    def _render_template(self, template_src, model, res_ids, engine='inline_template', add_context=None, options=None):
        if len(self) == 1 and engine in ('inline_template', 'qweb'):
            template_ids = set(self._get_external_ids().get(self.id, []))
            # No writes to templates, emails, partners or rendered record
            # content. Native escaping, permissions and options stay in super.
            template_src = _brand_mail_source(template_ids, template_src, self.env._)
        return super()._render_template(template_src, model, res_ids, engine=engine,
                                        add_context=add_context, options=options)


class AccountEdiUbl(models.AbstractModel):
    _inherit = 'account.edi.ubl'

    def _import_attachments(self, invoice, tree):
        prior_main = invoice.message_main_attachment_id
        supplied_documents = tree.findall('./{*}AdditionalDocumentReference')
        attachments = super()._import_attachments(invoice, tree)
        # The pinned native method generates a fallback PDF only if there is
        # no main/provided attachment. Never rename supplied or historical files.
        if (prior_main or supplied_documents or len(attachments) != 1 or
                attachments != invoice.message_main_attachment_id or
                attachments.res_model != 'account.move' or attachments.res_id != invoice.id or
                attachments.mimetype != 'application/pdf'):
            return attachments
        lang = self.env.lang or 'en_US'
        draft = get_translation('account_edi_ubl_cii', lang, 'Draft', ())
        invoice_name = invoice.display_name.replace(draft, '')
        native_name = get_translation('account_edi_ubl_cii', lang,
                                      '%(invoice_name)s - Generated by Odoo', {'invoice_name': invoice_name}) + '.pdf'
        if attachments.name == native_name:
            attachments.name = self.env._('%(invoice_name)s - Generated by JAKH ERP', invoice_name=invoice_name) + '.pdf'
        return attachments


class MailGatewayAllowed(models.Model):
    _inherit = 'mail.gateway.allowed'

    @api.model
    def get_empty_list_help(self, help_message):
        result = super().get_empty_list_help(help_message)
        parameters = self.env['ir.config_parameter'].sudo()
        limits = {
            'threshold': parameters.get_int('mail.gateway.loop.threshold') or 20,
            'minutes': parameters.get_int('mail.gateway.loop.minutes') or 120,
        }
        expected = Markup(get_translation('mail', self.env.lang or 'en_US', GATEWAY_HELP_SOURCE, ())) % limits
        if result != expected:
            return result
        return Markup(self.env._(
            '<p class="o_view_nocontent_smiling_face">Add addresses to the Allowed List</p>'
            '<p>To protect you from spam and reply loops, JAKH ERP automatically blocks emails '
            'past a threshold of <b>%(threshold)i</b> emails every <b>%(minutes)i</b> minutes. '
            'Add approved senders below if you need to receive more frequent updates from them.</p>',
            **limits,
        ))


class MailRenderMixin(models.AbstractModel):
    _inherit = 'mail.render.mixin'

    @api.model
    def _render_encapsulate(self, layout_xmlid, html, add_context=None, context_record=None):
        if (layout_xmlid == 'mail.mail_notification_light' and
                getattr(context_record, '_name', None) == 'mail.call.artifact'):
            lang = self.env.lang or 'en_US'
            call = context_record.discuss_call_history_id
            subject = get_translation('mail', lang, 'Meeting recording from “%(channel)s”',
                                      {'channel': call.channel_id.display_name})
            url = f'{context_record.get_base_url()}/odoo/discuss.call.history/{call.id}'
            link_label = get_translation('mail', lang, 'View recording', ())
            expected = Markup('<h2>%s</h2><p>%s</p><p><a href="%s">%s</a></p>') % (
                subject, get_translation('mail', lang, 'Your meeting recording is available in Odoo.', ()), url, link_label)
            if html == expected:
                html = Markup('<h2>%s</h2><p>%s</p><p><a href="%s">%s</a></p>') % (
                    subject, self.env._('Your meeting recording is available in JAKH ERP.'), url, link_label)
        return super()._render_encapsulate(layout_xmlid, html, add_context=add_context,
                                          context_record=context_record)


class ProductDocument(models.Model):
    _inherit = 'product.document'

    @api.onchange('url')
    def _onchange_url(self):
        try:
            return super()._onchange_url()
        except ValidationError as error:
            for document in self:
                if document.type == 'url' and document.url and not document.url.startswith(('https://', 'http://', 'ftp://')):
                    _brand_known_error(error, ValidationError, self.env, 'product',
                                       'Please enter a valid URL.\nExample: https://www.odoo.com\n\nInvalid URL: %s',
                                       self.env._('Please enter a valid URL.\nExample: https://example.com\n\nInvalid URL: %(url)s', url=document.url),
                                       (document.url,))
            raise


class ResLang(models.Model):
    _inherit = 'res.lang'

    def write(self, values):
        try:
            return super().write(values)
        except UserError as error:
            _brand_known_error(error, UserError, self.env, 'base',
                               'You cannot archive the language in which Odoo was setup as it is used by automated processes.',
                               self.env._('You cannot archive the language in which JAKH ERP was set up because automated processes use it.'))
            raise


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    def _handle_merge_pdfs_error(self, error=None, error_stream=None):
        try:
            return super()._handle_merge_pdfs_error(error=error, error_stream=error_stream)
        except UserError as exception:
            _brand_known_error(exception, UserError, self.env, 'base',
                               'Odoo is unable to merge the generated PDFs.',
                               self.env._('JAKH ERP is unable to merge the generated PDFs.'))
            raise

    def _merge_pdfs(self, streams, handle_error=None):
        try:
            return super()._merge_pdfs(streams, handle_error=handle_error)
        except UserError as error:
            _brand_known_error(error, UserError, self.env, 'base',
                               'Odoo is unable to merge the generated PDFs.',
                               self.env._('JAKH ERP is unable to merge the generated PDFs.'))
            raise

    def _render_qweb_pdf(self, report_ref, res_ids=None, data=None):
        try:
            return super()._render_qweb_pdf(report_ref, res_ids=res_ids, data=data)
        except RedirectWarning as error:
            if type(error) is RedirectWarning and len(error.args) >= 3 and isinstance(error.args[1], dict):
                domain = error.args[1].get('domain')
                if (isinstance(domain, list) and len(domain) == 1 and
                        isinstance(domain[0], (tuple, list)) and len(domain[0]) == 3 and
                        domain[0][0] == 'id' and domain[0][1] == 'in' and isinstance(domain[0][2], list)):
                    count = len(domain[0][2])
                    _brand_known_error(error, RedirectWarning, self.env, 'base',
                                       'Odoo is unable to merge the generated PDFs because of %(num_errors)s corrupted file(s)',
                                       self.env._('JAKH ERP is unable to merge the generated PDFs because of %(num_errors)s corrupted file(s)', num_errors=count),
                                       {'num_errors': count})
            raise
