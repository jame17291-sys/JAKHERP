"""No vendor name in what people read (R40, owner decision of 15 November 2026: "I do not want Odoo anywhere")."""
import json
import re
from unittest.mock import patch

from lxml import html

from odoo import api
from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..models import vendor_name
from ..models.vendor_name import brand_error, without_vendor

VENDOR = re.compile(r'Odoo|أودو')


@tagged('post_install', '-at_install', 'jakh')
class VendorNameTests(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')

    def test_words_and_links(self):
        self.assertEqual(without_vendor('Odoo will automatically warn you'), 'JAKH ERP will automatically warn you')
        self.assertEqual(without_vendor('سوف يقوم أودو بتنبيهك'), 'سوف يقوم JAKH ERP بتنبيهك')
        self.assertEqual(without_vendor('يدعوك للاتصال بأودو'), 'يدعوك إلى JAKH ERP')
        self.assertEqual(without_vendor('<a href="https://www.odoo.com/documentation/x">Docs</a>'), '<a href="/jakh/help">Docs</a>')
        self.assertEqual(without_vendor('/odoo/action-1'), '/odoo/action-1', 'technical paths are not words')
        self.assertEqual(without_vendor(without_vendor('Odoo S.A.')), 'JAKH ERP')

    def test_native_data_people_read_has_no_vendor_name(self):
        Vendor = self.env['jakh.vendor.name']
        self.assertEqual(Vendor._jakh_remove(), 0, 'already done at install/update: idempotent')
        for model, field in vendor_name.FIELDS:
            with self.subTest(model=model, field=field):
                self.assertFalse(Vendor._jakh_naming(model, field))
        tip = self.env['digest.tip'].sudo().search([], limit=1)
        if tip:
            self.env.cr.execute("UPDATE digest_tip SET name = %s::jsonb WHERE id = %s",
                                (json.dumps({'en_US': 'Tip: Odoo has a calculator', 'ar_001': 'نصيحة: الآلة الحاسبة في أودو'}), tip.id))
            tip.invalidate_recordset(['name'])
            self.assertGreaterEqual(Vendor._jakh_remove(), 1)
            self.assertEqual(tip.with_context(lang='en_US').name, 'Tip: JAKH ERP has a calculator')
            self.assertEqual(tip.with_context(lang='ar_001').name, 'نصيحة: الآلة الحاسبة في JAKH ERP')
        for xmlid in vendor_name.PRESET_WORDING:
            preset = self.env.ref(xmlid, raise_if_not_found=False)
            if preset:
                for lang in ('en_US', 'ar_001'):
                    self.assertNotIn('Odoo', preset.with_context(lang=lang).description or '', (xmlid, lang))
        self.assertFalse(self.env.ref('mail.ir_cron_module_update_notification').active, 'no vendor messages in the channel')

    def test_field_labels_help_and_options_of_every_model(self):
        """Every model's field metadata as screens read it, in English and Arabic; licence names stay exact."""
        found = []
        for lang in ('en_US', 'ar_001'):
            for model in sorted(self.env.registry.models):
                Model = self.env[model].with_context(lang=lang)
                if Model._abstract and model != 'base':
                    continue
                try:
                    description = Model.fields_get(attributes=['string', 'help', 'placeholder', 'selection'])
                except Exception:  # noqa: BLE001 - a model that cannot describe itself is not a screen
                    continue
                for name, field in description.items():
                    texts = [field.get('string'), field.get('help'), field.get('placeholder')]
                    texts += [label for _value, label in field.get('selection') or [] if isinstance(field.get('selection'), list)]
                    if name != 'license' and any(isinstance(text, str) and VENDOR.search(text) for text in texts):
                        found.append((lang, model, name))
        self.assertEqual(found, [])
        licence = dict(self.env['ir.module.module'].fields_get(['license'])['license']['selection'])
        self.assertIn('رخصة ملكية أودو V1.0' if self.env.lang == 'ar_001' else 'Odoo Proprietary License v1.0', licence.values(), 'licence names are legal identities, unchanged')

    def test_error_message_keeps_its_type_and_arguments(self):
        error = UserError('Odoo is currently processing another module operation.')
        self.assertIs(brand_error(error), error)
        self.assertEqual(error.args[0], 'JAKH ERP is currently processing another module operation.')
        unchanged = UserError('Nothing to rename')
        self.assertEqual(brand_error(unchanged).args, ('Nothing to rename',))

    def test_views_and_templates(self):
        def arch(xmlid, model):
            view = self.env.ref(xmlid)
            return self.env[model].with_context(lang='en_US').get_view(view.id, view_type=view.type)['arch']
        merge = arch('base.base_partner_merge_automatic_wizard_form', 'base.partner.merge.automatic.wizard')
        self.assertNotIn('Odoo', merge)
        self.assertIn('proposed for merging', merge)
        self.assertNotIn('odoo.com/pricing', arch('payment.payment_provider_form', 'payment.provider'))
        kanban = arch('payment.payment_provider_kanban', 'payment.provider')
        self.assertNotIn('odoo.com/pricing', kanban)
        self.assertNotIn('>Enterprise<', kanban)
        self.assertNotIn('oi_odoo', arch('mail.mail_activity_schedule_view_form', 'mail.activity.schedule'))
        terms = self.env['ir.qweb']._render('account.account_default_terms_and_conditions', {'company_name': 'Sandstone Fit-Out LLC'})
        self.assertNotIn('Odoo', str(terms))
        alert = self.env['ir.qweb']._render('mail.account_security_alert', {
            'user': self.env.user, 'content': 'Synthetic', 'event_datetime': self.env.cr.now(), 'ip_address': '127.0.0.1',
            'suggest_2fa': True, 'suggest_password_reset': False, 'format_datetime': lambda value, dt_format=None: str(value)})
        self.assertNotIn('odoo.com', str(alert))
        self.assertIn('/jakh/help', str(alert))

    def test_every_bundle_carries_the_translated_text_patch(self):
        for bundle in ('web.assets_web', 'web.assets_frontend', 'mail.assets_public'):
            with self.subTest(bundle=bundle):
                js = self.env['ir.qweb']._get_asset_bundle(bundle, css=False).js().raw.decode()
                self.assertIn('My Odoo.com account', js)
                self.assertIn('JAKH Assistant', js)


@tagged('post_install', '-at_install', 'jakh')
class VendorNameHttpTests(HttpCase):
    def test_sign_in_link_preview(self):
        response = self.url_open('/web/login?redirect=/odoo')
        self.assertEqual(response.status_code, 200)
        page = html.fromstring(response.content)
        description = page.xpath("//meta[@property='og:description']/@content")
        image = page.xpath("//meta[@property='og:image']/@content")
        if description:  # the link-preview tags appear for /odoo redirects
            self.assertEqual(description, ['JAKH ERP: contracting ERP in English and Arabic.'])
            self.assertTrue(image and '/jakh/brand/icon/512.png' in image[0], image)
            self.assertNotIn('Odoo', ' '.join(page.xpath('//meta/@content')))

    def test_user_error_reaches_the_dialog_without_vendor_name(self):
        user = new_test_user(self.env, login='jakh.vendor.rpc', groups='base.group_user', context={'no_reset_password': True})
        self.authenticate(user.login, user.login)
        Partner = type(self.env['res.partner'])

        @api.model
        def refuse(model, *args, **kwargs):
            raise UserError('Odoo cannot do that; أودو لا يستطيع.')
        with patch.object(Partner, 'name_search', refuse):
            response = self.url_open('/web/dataset/call_kw/res.partner/name_search', data=json.dumps({
                'jsonrpc': '2.0', 'method': 'call', 'id': 1,
                'params': {'model': 'res.partner', 'method': 'name_search', 'args': [], 'kwargs': {'name': 'x'}}}),
                headers={'Content-Type': 'application/json'})
        error = response.json()['error']['data']
        self.assertTrue(error['name'].endswith('.exceptions.UserError'), 'the exception type is unchanged: %r' % (error,))
        self.assertEqual(error['message'], 'JAKH ERP cannot do that; JAKH ERP لا يستطيع.')
