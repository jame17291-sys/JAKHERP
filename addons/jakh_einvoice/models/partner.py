from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    jakh_einvoice_tin = fields.Char(string='UAE tax identification number (TIN)', size=10,
                                    help='10 digits. Only for a business without a VAT number: with one, its first 10 digits are used.')
    jakh_registration_type = fields.Selection([('TL', 'Trade licence'), ('CL', 'Commercial or other licence'), ('EID', 'Emirates ID'),
                                               ('PAS', 'Passport'), ('CD', 'Cabinet decision')], string='Legal registration')
    jakh_registration_number = fields.Char(string='Registration number')
    jakh_registration_authority = fields.Char(string='Licence issued by')
    jakh_registration_country_id = fields.Many2one('res.country', string='Passport issued by')
