"""The "Drafted by assistant" field on every record type the assistant can draft (spec: "Every
draftable record gets drafted_by_assistant, holding the job or conversation id"; ticket JA-06).

The field is set only by the assistant's draft_record tool (phase 1) and never by a user; it drives
the "Drafted by assistant" label on the record's screen.
"""
from odoo import fields, models

ORIGINS = [('jakh.assistant.conversation', 'Assistant conversation'), ('jakh.assistant.job', 'Assistant job'),
           ('jakh.assistant.voice.note', 'Site note')]
# draft_record's draft types and the JAKH model each creates.
DRAFTABLE = {
    'payment_application': 'jakh.payment.certificate',
    'letter': 'jakh.project.correspondence',
    'notice': 'jakh.project.correspondence',
    'variation': 'jakh.project.variation',
    'purchase_order': 'purchase.order',
    'diary_entry': 'jakh.site.diary',
}


class DraftedByAssistant(models.AbstractModel):
    _name = 'jakh.assistant.drafted.mixin'
    _description = 'Drafted by the assistant'

    drafted_by_assistant = fields.Reference(ORIGINS, string='Drafted by assistant', readonly=True, copy=False,
                                            help='The assistant conversation or job that drafted this record.')


class PaymentCertificate(models.Model):
    _name = 'jakh.payment.certificate'
    _inherit = ['jakh.payment.certificate', 'jakh.assistant.drafted.mixin']


class ProjectCorrespondence(models.Model):
    _name = 'jakh.project.correspondence'
    _inherit = ['jakh.project.correspondence', 'jakh.assistant.drafted.mixin']


class ProjectVariation(models.Model):
    _name = 'jakh.project.variation'
    _inherit = ['jakh.project.variation', 'jakh.assistant.drafted.mixin']


class PurchaseOrder(models.Model):
    _name = 'purchase.order'
    _inherit = ['purchase.order', 'jakh.assistant.drafted.mixin']


class SiteDiary(models.Model):
    _name = 'jakh.site.diary'
    _inherit = ['jakh.site.diary', 'jakh.assistant.drafted.mixin']
