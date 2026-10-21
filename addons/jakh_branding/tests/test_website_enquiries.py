"""Website enquiries: private intake, administrator notification and jakh.net/enquiries."""
import hashlib
import json
import uuid

from lxml import html

from odoo import Command
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from ..models.website_enquiry import INTAKE_KEY_PARAMETER

KEY = 'synthetic-intake-' + 'k' * 40


def payload(**values):
    return {'type': 'demo', 'name': 'Synthetic Prospect', 'email': 'prospect@example.test',
            'company': 'Synthetic Contracting', 'message': 'Please show the certificate workflow.',
            'phone': '+971 50 000 0000', 'role': 'director', 'companySize': '11-50', 'contactTopic': '',
            'language': 'ar', 'submissionId': str(uuid.uuid4()), **values}


@tagged('post_install', '-at_install', 'jakh')
class TestWebsiteEnquiries(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str(INTAKE_KEY_PARAMETER, hashlib.sha256(KEY.encode()).hexdigest())
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.admin_user = new_test_user(cls.env, login='qa.enquiry.admin', password='qa.enquiry.admin.pass',
                                       groups='base.group_system', context=context,
                                       company_id=cls.env.company.id, company_ids=[Command.set(cls.env.company.ids)])
        cls.staff = new_test_user(cls.env, login='qa.enquiry.staff', password='qa.enquiry.staff.pass',
                                  groups='base.group_user', context=context)

    def intake(self, body, key=KEY):
        headers = {'Content-Type': 'application/json'}
        if key:
            headers['Authorization'] = 'Bearer ' + key
        return self.url_open('/jakh-intake/enquiry', data=json.dumps(body) if not isinstance(body, str) else body,
                             headers=headers)

    def test_intake_requires_the_key_validates_and_never_duplicates_a_retry(self):
        Enquiry = self.env['jakh.website.enquiry']
        body = payload()
        for key in (None, 'wrong-' + 'x' * 40, KEY[:-1]):
            self.assertEqual(self.intake(body, key=key).status_code, 401)
        self.assertFalse(Enquiry.search([('submission_id', '=', body['submissionId'])]))
        for bad in (payload(email='not-an-email'), payload(type='newsletter'), payload(message='short'),
                    payload(language='fr'), payload(submissionId='x'), '{not json'):
            self.assertEqual(self.intake(bad).status_code, 400, bad)
        first = self.intake(body)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(self.intake(body).json()['id'], first.json()['id'])
        enquiry = Enquiry.search([('submission_id', '=', body['submissionId'])])
        self.assertEqual(len(enquiry), 1)
        self.assertEqual((enquiry.kind, enquiry.language, enquiry.role, enquiry.state), ('demo', 'ar', 'director', 'new'))
        notified = enquiry.message_ids.filtered(lambda message: '/enquiries/%s' % enquiry.id in message.body)
        self.assertTrue(notified)
        self.assertIn(self.admin_user.partner_id, notified.partner_ids)
        self.assertNotIn(self.staff.partner_id, notified.partner_ids)
        inbox = notified.notification_ids.filtered(lambda notification: notification.res_partner_id == self.admin_user.partner_id)
        self.assertEqual(inbox.mapped('notification_type'), ['inbox'], 'An email preference or outage must not hide a new enquiry')

    def test_only_administrators_open_and_handle_enquiries(self):
        enquiry = self.env['jakh.website.enquiry'].sudo()._intake(payload(name='Visible <b>Prospect</b>'))
        anonymous = self.url_open('/enquiries', allow_redirects=False)
        self.assertIn(anonymous.status_code, (302, 303))
        self.assertIn('/web/login', anonymous.headers['Location'])
        self.authenticate('qa.enquiry.staff', 'qa.enquiry.staff.pass')
        self.assertEqual(self.url_open('/enquiries').status_code, 403)
        self.assertEqual(self.url_open('/enquiries/%s' % enquiry.id).status_code, 403)
        self.authenticate('qa.enquiry.admin', 'qa.enquiry.admin.pass')
        listing = self.url_open('/enquiries')
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.headers.get('Cache-Control'), 'no-store')
        document = html.fromstring(listing.content)
        self.assertTrue(document.xpath("//a[@href='/enquiries/%s']" % enquiry.id))
        self.assertNotIn('<b>Prospect</b>', listing.text, 'Visitor input must be escaped')
        detail = html.fromstring(self.url_open('/enquiries/%s' % enquiry.id).content)
        token = detail.xpath("//input[@name='csrf_token']/@value")[0]
        saved = self.url_open('/enquiries/%s' % enquiry.id, data={
            'csrf_token': token, 'state': 'contacted', 'follow_up_date': '2026-11-02', 'notes': 'Called; demo next week.'})
        self.assertEqual(saved.status_code, 200)
        enquiry.invalidate_recordset()
        self.assertEqual((enquiry.state, str(enquiry.follow_up_date), enquiry.notes),
                         ('contacted', '2026-11-02', 'Called; demo next week.'))
        self.assertEqual(self.url_open('/enquiries?status=contacted&q=Prospect').status_code, 200)
        self.assertEqual(self.url_open('/enquiries/999999999').status_code, 404)

    def test_notification_opens_a_compact_enquiry_screen(self):
        Enquiry = self.env['jakh.website.enquiry'].with_user(self.admin_user)
        form = Enquiry.get_view(view_type='form')
        self.assertEqual(form['id'], self.env.ref('jakh_branding.view_website_enquiry_form').id)
        arch = html.fromstring(form['arch'])
        self.assertFalse(arch.xpath("//field[@name='submission_id']"), 'Technical keys stay off the screen')
        self.assertTrue(arch.xpath("//field[@name='state'][@widget='statusbar']"))
        self.assertEqual(Enquiry.get_view(view_type='list')['id'],
                         self.env.ref('jakh_branding.view_website_enquiry_list').id)

    def test_staff_cannot_read_enquiries_through_the_orm(self):
        enquiry = self.env['jakh.website.enquiry'].sudo()._intake(payload())
        self.assertFalse(self.env['jakh.website.enquiry'].with_user(self.staff).has_access('read'))
        self.assertTrue(enquiry.with_user(self.admin_user).name)
