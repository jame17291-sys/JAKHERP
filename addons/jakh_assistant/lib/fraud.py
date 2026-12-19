"""Bank-detail fraud flag (spec: "Bank-detail fraud flag"; ticket JA-44). DB-free.

A request to change where a supplier or subcontractor is paid is the most common payment fraud: it
never becomes a proposal or a data fix. JAKH refuses it and tells finance it may be fraud.
"""
import re

_TEXT = re.compile(
    r'(?i)(\biban\b|\bswift\b|\bbic\b|sort code|routing number|bank (account|details?|info(rmation)?)'
    r'|account (number|no\.?|details)|remit(tance)? (to|details)|beneficiary (account|bank)'
    r'|pay(ment)?s? (to|into) (our|the|a) new|new (bank|account)'
    r'|الحساب البنكي|حساب بنكي|رقم الحساب|آيبان|ايبان|البيانات البنكية|بيانات الحساب)')
_CHANGE = re.compile(r'(?i)(chang|updat|new|replac|amend|switch|correct|غي|حدّ|حد|جديد|استبدال|تعديل)')
BANK_FIELDS = frozenset({'bank_ids', 'acc_number', 'bank_account_id', 'partner_bank_id', 'iban', 'bank_id',
                         'acc_holder_name', 'aba_routing', 'swift', 'bic'})
BANK_MODELS = frozenset({'res.partner.bank', 'res.bank'})


def asks_bank_change(*texts):
    """True when the text talks about bank or payment details and about changing them."""
    joined = ' '.join(text or '' for text in texts)
    return bool(_TEXT.search(joined) and _CHANGE.search(joined))


def touches_bank_details(model, field):
    return model in BANK_MODELS or field in BANK_FIELDS
