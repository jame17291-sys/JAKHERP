"""Who decides what: choices each company makes (2 January 2027).

They came up while every workflow was walked through. A new company starts with the recommended choice
(scripts/customer_product.py); a company that is already running keeps working as before until an administrator
changes it in Settings, so the fields themselves start off.
"""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

OWNER = 'jakh_core.group_platform_owner'


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_owner_named_only = fields.Boolean(
        string='The platform owner approves only when a rule names them',
        help='The platform owner holds every role, so they count as an approver of every step given to a role. With this on, '
             'they approve a step only when it names them, or when nobody else can.')
    jakh_reviewer_can_approve = fields.Boolean(
        string='The reviewer of a drawing must be able to approve it',
        help='A revision is not submitted to a reviewer whose role cannot approve drawings.')
    jakh_action_owner_replies = fields.Boolean(
        string='The action owner of a letter records the reply',
        help='The person named as action owner reads that letter and records and registers the reply to it, as document control does.')
    jakh_recall_raiser_decides = fields.Boolean(
        string='The inspector who raised a supplier recall also decides its lots',
        help='A director who did not raise it still closes the recall.')
    jakh_payroll_director = fields.Boolean(
        string='A director approves payroll when there is no second HR Manager',
        help='A Construction Director then approves the prepared payroll. They never approve one they prepared.')
    jakh_bill_waits_for_bank = fields.Boolean(
        string='A paid bill shows "In payment" until the bank confirms it',
        help='Only what the bill shows: its payment, the journal entries and the amounts stay as they are. Turn it on once bank '
             'statements are matched in JAKH ERP, as nothing else confirms a payment.')
    jakh_count_second_person_value = fields.Monetary(
        string='Second person for stock counts above', currency_field='currency_id',
        help='When the difference of a count is worth more than this, somebody other than the person who counted applies it. 0: no limit.')

    @api.constrains('jakh_count_second_person_value')
    def _check_count_second_person_value(self):
        if self.filtered(lambda company: company.jakh_count_second_person_value < 0):
            raise ValidationError(self.env._('The limit for stock counts cannot be negative.'))


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_owner_named_only = fields.Boolean(related='company_id.jakh_owner_named_only', readonly=False)
    jakh_reviewer_can_approve = fields.Boolean(related='company_id.jakh_reviewer_can_approve', readonly=False)
    jakh_action_owner_replies = fields.Boolean(related='company_id.jakh_action_owner_replies', readonly=False)
    jakh_recall_raiser_decides = fields.Boolean(related='company_id.jakh_recall_raiser_decides', readonly=False)
    jakh_payroll_director = fields.Boolean(related='company_id.jakh_payroll_director', readonly=False)
    jakh_bill_waits_for_bank = fields.Boolean(related='company_id.jakh_bill_waits_for_bank', readonly=False)
    jakh_duties_currency_id = fields.Many2one(related='company_id.currency_id', string='Currency of the limits')
    jakh_count_second_person_value = fields.Monetary(related='company_id.jakh_count_second_person_value', readonly=False,
                                                     currency_field='jakh_duties_currency_id')


def without_owner(users, company, holders=None):
    """``users`` less the platform owners who are among them only because they hold every role. ``holders`` are the people
    who were given the role itself. When nobody else is left they stay, so a step always has somebody."""
    if not company.sudo().jakh_owner_named_only:
        return users
    owners = users.env.ref(OWNER).sudo().all_user_ids
    return (users - (owners - holders if holders is not None else owners)) or users
