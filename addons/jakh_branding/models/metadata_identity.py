"""Exact, scoped presentation metadata; no record values or field definitions change."""
from functools import lru_cache

from odoo import api, models
from odoo.addons.base.models.ir_model import field_xmlid, selection_xmlid
from odoo.tools.translate import get_po_paths, get_translations_for_references


# Native source and explicit replacement for each confirmed product-owned field.
# Provider pricing and Enterprise dependency descriptions retain their real owner.
FIELD_PRESENTATION = {
    ('ir.sequence', 'padding', 'help'): (
        'base',
        "Odoo will automatically adds some '0' on the left of the 'Next Number' to get the required padding size.",
        'ir.sequence:padding:help',
    ),
    ('ir.ui.menu', 'group_ids', 'help'): (
        'base',
        "If you have groups, the visibility of this menu will be based on these groups. If this field is empty, Odoo will compute visibility based on the related object's read access.",
        'ir.ui.menu:group_ids:help',
    ),
    ('ir.mail_server', 'from_filter', 'help'): (
        'base',
        'Comma-separated list of addresses or domains for which this server can be used.\ne.g.: "notification@odoo.com" or "odoo.com"',
        'ir.mail_server:from_filter:help',
    ),
    ('account.payment.register', 'payment_method_line_id', 'help'): (
        'account',
        'Manual: Pay or Get paid by any method outside of Odoo.\nPayment Providers: Each payment provider has its own Payment Method. Request a transaction on/to a card thanks to a payment token saved by the partner when buying or subscribing online.\nCheck: Pay bills by check and print it from Odoo.\nBatch Deposit: Collect several customer checks at once generating and submitting a batch deposit to your bank. Module account_batch_payment is necessary.\nSEPA Credit Transfer: Pay in the SEPA zone by submitting a SEPA Credit Transfer file to your bank. Module account_sepa is necessary.\nSEPA Direct Debit: Get paid in the SEPA zone thanks to a mandate your partner will have granted to you. Module account_sepa is necessary.\n',
        'account.payment.register:payment_method_line_id:help',
    ),
    ('account.financial.year.op', 'opening_date', 'help'): (
        'account',
        'Date from which the accounting is managed in Odoo. It is the date of the opening entry.',
        'account.financial.year.op:opening_date:help',
    ),
    ('account.journal', 'invoice_reference_model', 'help'): (
        'account',
        'You can choose different models for each type of reference. The default one is the Odoo reference.',
        'account.journal:invoice_reference_model:help',
    ),
    ('account.journal', 'inbound_payment_method_line_ids', 'help'): (
        'account',
        'Manual: Get paid by any method outside of Odoo.\nPayment Providers: Each payment provider has its own Payment Method. Request a transaction on/to a card thanks to a payment token saved by the partner when buying or subscribing online.\nBatch Deposit: Collect several customer checks at once generating and submitting a batch deposit to your bank. Module account_batch_payment is necessary.\nSEPA Direct Debit: Get paid in the SEPA zone thanks to a mandate your partner will have granted to you. Module account_sepa is necessary.\n',
        'account.journal:inbound_payment_method_line_ids:help',
    ),
    ('account.journal', 'outbound_payment_method_line_ids', 'help'): (
        'account',
        'Manual: Pay by any method outside of Odoo.\nCheck: Pay bills by check and print it from Odoo.\nSEPA Credit Transfer: Pay in the SEPA zone by submitting a SEPA Credit Transfer file to your bank. Module account_sepa is necessary.\n',
        'account.journal:outbound_payment_method_line_ids:help',
    ),
    ('account.journal', 'alias_name', 'help'): (
        'account',
        'Send one separate email for each invoice.\nAny file extension will be accepted.\nOnly PDF and XML files will be interpreted by Odoo',
        'account.journal:alias_name:help',
    ),
    ('account.payment', 'payment_method_line_id', 'help'): (
        'account',
        'Manual: Pay or Get paid by any method outside of Odoo.\nPayment Providers: Each payment provider has its own Payment Method. Request a transaction on/to a card thanks to a payment token saved by the partner when buying or subscribing online.\nCheck: Pay bills by check and print it from Odoo.\nBatch Deposit: Collect several customer checks at once generating and submitting a batch deposit to your bank. Module account_batch_payment is necessary.\nSEPA Credit Transfer: Pay in the SEPA zone by submitting a SEPA Credit Transfer file to your bank. Module account_iso20022 is necessary.\nSEPA Direct Debit: Get paid in the SEPA zone thanks to a mandate your partner will have granted to you. Module account_iso20022 is necessary.\nU.S. ISO20022: Pay in the US by submitting an ISO20022 file to your bank. Module account_iso20022 is necessary.\n',
        'account.payment:payment_method_line_id:help',
    ),
    ('barcode.rule', 'gs1_content_type', 'help'): (
        'barcodes_gs1_nomenclature',
        "The GS1 content type defines what kind of data the rule will process the barcode as:        * Date: the barcode will be converted into a Odoo datetime;        * Measure: the barcode's value is related to a specific unit;        * Numeric Identifier: fixed length barcode following a specific encoding;        * Alpha-Numeric Name: variable length barcode.",
        'barcode.rule:gs1_content_type:help',
    ),
    ('mail.compose.message', 'auto_delete', 'help'): (
        'mail',
        "This option permanently removes any track of email after it's been sent, including from the Technical menu in the Settings, in order to preserve storage space of your Odoo database.",
        'mail.compose.message:auto_delete:help',
    ),
    ('mail.template', 'auto_delete', 'help'): (
        'mail',
        "This option permanently removes any track of email after it's been sent, including from the Technical menu in the Settings, in order to preserve storage space of your Odoo database.",
        'mail.template:auto_delete:help',
    ),
    ('mail.push.device', 'keys', 'help'): (
        'mail',
        "It's refer to browser keys used by the notification: \n- p256dh: It's the subscription public key generated by the browser. The browser will \n          keep the private key secret and use it for decrypting the payload\n- auth: The auth value should be treated as a secret and not shared outside of Odoo",
        'mail.push.device:keys:help',
    ),
    ('mail.alias', 'alias_name', 'help'): (
        'mail',
        "The name of the email alias, e.g. 'jobs' if you want to catch emails for <jobs@example.odoo.com>",
        'mail.alias:alias_name:help',
    ),
    ('mail.alias', 'alias_model_id', 'help'): (
        'mail',
        'The model (Odoo Document Kind) to which this alias corresponds. Any incoming email that does not reply to an existing record will cause the creation of a new record of this model (e.g. a Project Task)',
        'mail.alias:alias_model_id:help',
    ),
    ('res.config.settings', 'alias_domain_id', 'help'): (
        'mail',
        'If you have setup a catch-all email domain redirected to the Odoo server, enter the domain name here.',
        'res.config.settings:alias_domain_id:help',
    ),
    ('mail.mail', 'auto_delete', 'help'): (
        'mail',
        "This option permanently removes any track of email after it's been sent, including from the Technical menu in the Settings, in order to preserve storage space of your Odoo database.",
        'mail.mail:auto_delete:help',
    ),
    ('res.users', 'odoobot_state', 'string'): (
        'mail_bot',
        'OdooBot Status',
        'res.users:odoobot_state:string',
    ),
    ('payment.provider', 'support_refund', 'help'): (
        'payment',
        'Refund is a feature allowing to refund customers directly from the payment in Odoo.',
        'payment.provider:support_refund:help',
    ),
    ('payment.provider', 'capture_manually', 'help'): (
        'payment',
        'Capture the amount from Odoo, when the delivery is completed. Use this if you want to charge your customers cards only when you are sure you can ship the goods to them.',
        'payment.provider:capture_manually:help',
    ),
    ('payment.method', 'support_refund', 'help'): (
        'payment',
        'Refund is a feature allowing to refund customers directly from the payment in Odoo.',
        'payment.method:support_refund:help',
    ),
    ('stock.picking.type', 'auto_show_allocation_report', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically show the allocation report (if there are moves to allocate to) when validating.',
        'stock.picking.type:auto_show_allocation_report:help',
    ),
    ('stock.picking.type', 'auto_print_delivery_slip', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically print the delivery slip of a picking when it is validated.',
        'stock.picking.type:auto_print_delivery_slip:help',
    ),
    ('stock.picking.type', 'auto_print_return_slip', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically print the return slip of a picking when it is validated.',
        'stock.picking.type:auto_print_return_slip:help',
    ),
    ('stock.picking.type', 'auto_print_product_labels', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically print the product labels of a picking when it is validated.',
        'stock.picking.type:auto_print_product_labels:help',
    ),
    ('stock.picking.type', 'auto_print_lot_labels', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically print the lot/SN labels of a picking when it is validated.',
        'stock.picking.type:auto_print_lot_labels:help',
    ),
    ('stock.picking.type', 'auto_print_reception_report', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically print the reception report of a picking when it is validated and has assigned moves.',
        'stock.picking.type:auto_print_reception_report:help',
    ),
    ('stock.picking.type', 'auto_print_reception_report_labels', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically print the reception report labels of a picking when it is validated.',
        'stock.picking.type:auto_print_reception_report_labels:help',
    ),
    ('stock.picking.type', 'auto_print_packages', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically print the packages and their contents of a picking when it is validated.',
        'stock.picking.type:auto_print_packages:help',
    ),
    ('stock.picking.type', 'auto_print_package_label', 'help'): (
        'stock',
        'If this checkbox is ticked, Odoo will automatically print the package label when "Put in Pack" button is used.',
        'stock.picking.type:auto_print_package_label:help',
    ),
}

# These declarations already have JAKH English help. A language installed later
# can still seed the native translated help in ir.model.fields. Recognize both
# exact source versions through their real catalog references, without changing
# stored help or accepting administrator-customized prose.
DURABLE_REPLACEMENT_SOURCES = {
    ('ir.sequence', 'padding', 'help'): 'JAKH ERP adds zeros to the left of the next number until it reaches the configured sequence size.',
    ('ir.ui.menu', 'group_ids', 'help'): 'Menu visibility follows the selected groups. If no groups are selected, JAKH ERP uses read access to the linked model.',
    ('ir.mail_server', 'from_filter', 'help'): 'Comma-separated list of addresses or domains for which this server can be used, for example notification@example.com or example.com.',
}

SELECTION_PRESENTATION = {
    ('account.report.expression', 'engine', 'domain'): (
        'account', 'Odoo Domain', 'account.report.expression:engine:domain',
    ),
}


# Translate replacements only after the exact source field has matched.
PRODUCT_TEXT = {
    'ir.sequence:padding:help': lambda env: env._('JAKH ERP adds zeros to the left of the next number until it reaches the configured sequence size.'),
    'ir.ui.menu:group_ids:help': lambda env: env._('Menu visibility follows the selected groups. If no groups are selected, JAKH ERP uses read access to the linked model.'),
    'ir.mail_server:from_filter:help': lambda env: env._('Comma-separated list of addresses or domains for which this server can be used, for example notification@example.com or example.com.'),
    'account.payment.register:payment_method_line_id:help': lambda env: env._('Manual: Pay or Get paid by any method outside of JAKH ERP.\nPayment Providers: Each payment provider has its own Payment Method. Request a transaction on/to a card thanks to a payment token saved by the partner when buying or subscribing online.\nCheck: Pay bills by check and print it from JAKH ERP.\nBatch Deposit: Collect several customer checks at once generating and submitting a batch deposit to your bank. Module account_batch_payment is necessary.\nSEPA Credit Transfer: Pay in the SEPA zone by submitting a SEPA Credit Transfer file to your bank. Module account_sepa is necessary.\nSEPA Direct Debit: Get paid in the SEPA zone thanks to a mandate your partner will have granted to you. Module account_sepa is necessary.\n'),
    'account.financial.year.op:opening_date:help': lambda env: env._('Date from which the accounting is managed in JAKH ERP. It is the date of the opening entry.'),
    'account.journal:invoice_reference_model:help': lambda env: env._('You can choose different models for each type of reference. The default is the full invoice reference.'),
    'account.journal:inbound_payment_method_line_ids:help': lambda env: env._('Manual: Get paid by any method outside of JAKH ERP.\nPayment Providers: Each payment provider has its own Payment Method. Request a transaction on/to a card thanks to a payment token saved by the partner when buying or subscribing online.\nBatch Deposit: Collect several customer checks at once generating and submitting a batch deposit to your bank. Module account_batch_payment is necessary.\nSEPA Direct Debit: Get paid in the SEPA zone thanks to a mandate your partner will have granted to you. Module account_sepa is necessary.\n'),
    'account.journal:outbound_payment_method_line_ids:help': lambda env: env._('Manual: Pay by any method outside of JAKH ERP.\nCheck: Pay bills by check and print it from JAKH ERP.\nSEPA Credit Transfer: Pay in the SEPA zone by submitting a SEPA Credit Transfer file to your bank. Module account_sepa is necessary.\n'),
    'account.journal:alias_name:help': lambda env: env._('Send one separate email for each invoice.\nAny file extension will be accepted.\nOnly PDF and XML files will be interpreted by JAKH ERP'),
    'account.payment:payment_method_line_id:help': lambda env: env._('Manual: Pay or Get paid by any method outside of JAKH ERP.\nPayment Providers: Each payment provider has its own Payment Method. Request a transaction on/to a card thanks to a payment token saved by the partner when buying or subscribing online.\nCheck: Pay bills by check and print it from JAKH ERP.\nBatch Deposit: Collect several customer checks at once generating and submitting a batch deposit to your bank. Module account_batch_payment is necessary.\nSEPA Credit Transfer: Pay in the SEPA zone by submitting a SEPA Credit Transfer file to your bank. Module account_iso20022 is necessary.\nSEPA Direct Debit: Get paid in the SEPA zone thanks to a mandate your partner will have granted to you. Module account_iso20022 is necessary.\nU.S. ISO20022: Pay in the US by submitting an ISO20022 file to your bank. Module account_iso20022 is necessary.\n'),
    'barcode.rule:gs1_content_type:help': lambda env: env._('The GS1 content type defines how the rule interprets barcode data: Date converts the value to a date/time; Measure relates the value to a specific unit; Numeric Identifier uses a fixed-length encoding; Alpha-Numeric Name uses a variable-length value.'),
    'mail.compose.message:auto_delete:help': lambda env: env._("This option permanently removes any track of email after it's been sent, including from the Technical menu in the Settings, in order to preserve storage space of your JAKH ERP database."),
    'mail.template:auto_delete:help': lambda env: env._("This option permanently removes any track of email after it's been sent, including from the Technical menu in the Settings, in order to preserve storage space of your JAKH ERP database."),
    'mail.push.device:keys:help': lambda env: env._("It's refer to browser keys used by the notification: \n- p256dh: It's the subscription public key generated by the browser. The browser will \n          keep the private key secret and use it for decrypting the payload\n- auth: The auth value should be treated as a secret and not shared outside of JAKH ERP"),
    'mail.alias:alias_name:help': lambda env: env._("The name of the email alias, for example 'jobs' to receive emails sent to jobs@example.com."),
    'mail.alias:alias_model_id:help': lambda env: env._('The document model linked to this alias. An incoming email that does not reply to an existing record creates a new record of this model, for example a project task.'),
    'res.config.settings:alias_domain_id:help': lambda env: env._('If you have setup a catch-all email domain redirected to the JAKH ERP server, enter the domain name here.'),
    'mail.mail:auto_delete:help': lambda env: env._("This option permanently removes any track of email after it's been sent, including from the Technical menu in the Settings, in order to preserve storage space of your JAKH ERP database."),
    'res.users:odoobot_state:string': lambda env: env._('JAKH Assistant Status'),
    'payment.provider:support_refund:help': lambda env: env._('Refund is a feature allowing to refund customers directly from the payment in JAKH ERP.'),
    'payment.provider:capture_manually:help': lambda env: env._('Capture the amount from JAKH ERP, when the delivery is completed. Use this if you want to charge your customers cards only when you are sure you can ship the goods to them.'),
    'payment.method:support_refund:help': lambda env: env._('Refund is a feature allowing to refund customers directly from the payment in JAKH ERP.'),
    'stock.picking.type:auto_show_allocation_report:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically show the allocation report (if there are moves to allocate to) when validating.'),
    'stock.picking.type:auto_print_delivery_slip:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically print the delivery slip of a picking when it is validated.'),
    'stock.picking.type:auto_print_return_slip:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically print the return slip of a picking when it is validated.'),
    'stock.picking.type:auto_print_product_labels:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically print the product labels of a picking when it is validated.'),
    'stock.picking.type:auto_print_lot_labels:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically print the lot/SN labels of a picking when it is validated.'),
    'stock.picking.type:auto_print_reception_report:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically print the reception report of a picking when it is validated and has assigned moves.'),
    'stock.picking.type:auto_print_reception_report_labels:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically print the reception report labels of a picking when it is validated.'),
    'stock.picking.type:auto_print_packages:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically print the packages and their contents of a picking when it is validated.'),
    'stock.picking.type:auto_print_package_label:help': lambda env: env._('If this checkbox is ticked, JAKH ERP will automatically print the package label when "Put in Pack" button is used.'),
    'account.report.expression:engine:domain': lambda env: env._('JAKH ERP Domain'),
}


@lru_cache(maxsize=256)
def _native_sources(module, model, field, attribute, source, language, selection_key=None):
    """Recognize only source-owned English or official native translated copy.

    Field help/labels are stored model translations, not Python code terms.
    A customer's own translated help is deliberately absent from this set.
    """
    sources = {source}
    if language and not language.startswith('en'):
        if selection_key is None:
            attribute = 'field_description' if attribute == 'string' else attribute
            reference = f'model:ir.model.fields,{attribute}:' + field_xmlid(module, model, field)
        else:
            reference = 'model:ir.model.fields.selection,name:' + selection_xmlid(module, model, field, selection_key)
        for path in get_po_paths(module, language):
            values = get_translations_for_references(path, [reference]).get(reference, {})
            if values.get(source):
                sources.add(values[source])
    return frozenset(sources)


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        result = super().fields_get(allfields=allfields, attributes=attributes)
        language = self.env.lang or 'en_US'
        changed = {}
        for (model, field, attribute), (module, source, replacement) in FIELD_PRESENTATION.items():
            if model != self._name or field not in result or attribute not in result[field]:
                continue
            original = result[field][attribute]
            if not isinstance(original, str):
                continue
            known = _native_sources(module, model, field, attribute, source, language)
            branded_source = DURABLE_REPLACEMENT_SOURCES.get((model, field, attribute))
            if branded_source:
                known |= _native_sources('jakh_branding', model, field, attribute, branded_source, language)
            if original in known:
                changed.setdefault(field, dict(result[field]))[attribute] = PRODUCT_TEXT[replacement](self.env)
        for (model, field, key), (module, source, replacement) in SELECTION_PRESENTATION.items():
            if model != self._name or field not in result or 'selection' not in result[field]:
                continue
            original = result[field]['selection']
            if not isinstance(original, (list, tuple)):
                continue
            choices = []
            matched = False
            for choice in original:
                if not isinstance(choice, (list, tuple)) or len(choice) != 2:
                    choices.append(choice)
                    continue
                value, label = choice
                if value == key and isinstance(label, str) and label in _native_sources(module, model, field, 'selection', source, language, key):
                    branded_choice = (value, PRODUCT_TEXT[replacement](self.env))
                    choices.append(list(branded_choice) if isinstance(choice, list) else branded_choice)
                    matched = True
                else:
                    choices.append(choice)
            if matched:
                changed.setdefault(field, dict(result[field]))['selection'] = tuple(choices) if isinstance(original, tuple) else choices
        return {**result, **changed} if changed else result
