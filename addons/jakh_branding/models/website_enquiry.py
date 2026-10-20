"""Website enquiries saved in the ERP and handled at jakh.net/enquiries.

Every public form on jakh.net is stored here first, so an enquiry survives an
email outage. Only system administrators can read these personal records.
"""
import hashlib
import hmac
import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from markupsafe import Markup

INTAKE_KEY_PARAMETER = 'jakh_branding.enquiry_intake_key_sha256'
KINDS = [('demo', 'Demo request'), ('contact', 'Contact'), ('resource', 'Checklist request')]
STATES = [('new', 'New'), ('contacted', 'Contacted'), ('demo_booked', 'Demo booked'),
          ('won', 'Won'), ('not_fit', 'Not a fit'), ('spam', 'Spam')]
ROLES = [('owner', 'Owner'), ('director', 'Director'), ('commercial', 'Commercial'), ('finance', 'Finance'),
         ('operations', 'Operations'), ('it', 'IT'), ('other', 'Other')]
SIZES = [('1-10', '1–10'), ('11-50', '11–50'), ('51-200', '51–200'), ('201-500', '201–500'), ('500+', '500+')]
TOPICS = [('sales', 'Sales'), ('implementation', 'Implementation'), ('support', 'Support'),
          ('privacy', 'Privacy'), ('other', 'Other')]
EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$")
SUBMISSION = re.compile(r'^[A-Za-z0-9-]{16,64}$')
CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')
SINGLE_LINE_CONTROL = re.compile(r'[\x00-\x1f\x7f]')


def _line(value, low, high):
    return isinstance(value, str) and not SINGLE_LINE_CONTROL.search(value) and low <= len(value.strip()) <= high


def clean_submission(payload):
    """Re-validate on the ERP side; the website's checks are not trusted alone."""
    if not isinstance(payload, dict):
        return None
    kind, name, email = payload.get('type'), payload.get('name'), payload.get('email')
    company, message = payload.get('company', ''), payload.get('message')
    phone, role = payload.get('phone', ''), payload.get('role', '')
    size, topic = payload.get('companySize', ''), payload.get('contactTopic', '')
    language, submission = payload.get('language', 'en'), payload.get('submissionId')
    if (kind not in dict(KINDS) or not _line(name, 2, 100) or not _line(company, 0 if kind == 'resource' else 1, 120)
            or not _line(email, 3, 254) or not EMAIL.match(email.strip())
            or not isinstance(message, str) or CONTROL.search(message) or not 10 <= len(message.strip()) <= 3000
            or not isinstance(phone, str) or len(phone) > 40 or SINGLE_LINE_CONTROL.search(phone)
            or role not in ('', *dict(ROLES)) or size not in ('', *dict(SIZES)) or topic not in ('', *dict(TOPICS))
            or language not in ('en', 'ar') or not isinstance(submission, str) or not SUBMISSION.match(submission)):
        return None
    return {'submission_id': submission, 'kind': kind, 'name': name.strip(), 'email': email.strip(),
            'company': company.strip(), 'message': message.replace('\r\n', '\n').strip(), 'phone': phone.strip(),
            'role': role or False, 'company_size': size or False, 'contact_topic': topic or False,
            'language': language}


class WebsiteEnquiry(models.Model):
    _name = 'jakh.website.enquiry'
    _description = 'Website enquiry'
    _inherit = ['mail.thread']
    _order = 'received_at desc, id desc'
    _rec_name = 'name'

    submission_id = fields.Char(required=True, readonly=True, index=True, copy=False)
    kind = fields.Selection(KINDS, string='Form', required=True, readonly=True)
    name = fields.Char(required=True, readonly=True)
    email = fields.Char(required=True, readonly=True)
    company = fields.Char(readonly=True)
    phone = fields.Char(readonly=True)
    role = fields.Selection(ROLES, readonly=True)
    company_size = fields.Selection(SIZES, readonly=True)
    contact_topic = fields.Selection(TOPICS, readonly=True)
    message = fields.Text(readonly=True)
    language = fields.Selection([('en', 'English'), ('ar', 'Arabic')], required=True, default='en', readonly=True)
    received_at = fields.Datetime(required=True, readonly=True, default=fields.Datetime.now)
    state = fields.Selection(STATES, string='Status', required=True, default='new', tracking=True)
    follow_up_date = fields.Date(string='Follow up on', tracking=True)
    notes = fields.Text(string='Internal notes')
    previous_count = fields.Integer(compute='_compute_previous_count', string='Earlier enquiries from this email')

    _submission_unique = models.Constraint('UNIQUE(submission_id)', 'This website submission was already saved.')

    @api.depends('email', 'received_at')
    def _compute_previous_count(self):
        for enquiry in self:
            enquiry.previous_count = self.search_count([
                ('email', '=ilike', enquiry.email), ('id', '!=', enquiry.id),
                ('received_at', '<=', enquiry.received_at)]) if enquiry.id else 0

    @api.model
    def _check_administrator(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only administrators can open website enquiries.'))

    @api.model
    def _intake_key_matches(self, presented):
        expected = self.env['ir.config_parameter'].sudo().get_str(INTAKE_KEY_PARAMETER) or ''
        if not expected or not isinstance(presented, str) or len(presented) < 32:
            return False
        digest = hashlib.sha256(presented.encode()).hexdigest()
        return hmac.compare_digest(digest, expected)

    @api.model
    def _intake(self, payload):
        """Store one submission once and notify administrators. Called with sudo."""
        values = clean_submission(payload)
        if values is None:
            raise ValidationError(self.env._('The website enquiry is not valid.'))
        existing = self.search([('submission_id', '=', values['submission_id'])], limit=1)
        if existing:
            return existing
        enquiry = self.create(values)
        enquiry._notify_administrators()
        return enquiry

    def _notify_get_recipients(self, message, **kwargs):
        # Deliver new-enquiry alerts to the ERP inbox (and its browser/phone
        # push) even when a user's preference is email, so an email outage can
        # never hide a lead. Only internal users are ever recipients here.
        recipients = super()._notify_get_recipients(message, **kwargs)
        for recipient in recipients:
            if recipient.get('uid') and not recipient.get('ushare'):
                recipient['notif'] = 'inbox'
        return recipients

    def _notify_administrators(self):
        self.ensure_one()
        group = self.env.ref('base.group_system')
        partners = group.all_user_ids.filtered(lambda user: user.active and not user.share).partner_id
        kind = dict(self._fields['kind']._description_selection(self.env))[self.kind]
        template = self.env._('New %(kind)s from %(name)s (%(company)s). <a href="%(url)s">Open the enquiry</a>')
        body = Markup(template) % {'kind': kind.lower(), 'name': self.name,
                                   'company': self.company or self.email, 'url': '/enquiries/%s' % self.id}
        self.message_post(body=body, partner_ids=partners.ids, subtype_xmlid='mail.mt_comment',
                          message_type='notification')
