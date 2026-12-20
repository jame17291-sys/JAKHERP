"""HR-14b (HR Phase 2, December 2026): a worker's mobile number as their phone sign-in (pure, no ORM).

A number is kept in one international form, '+' and 8 to 15 digits (for example +971501234567), whatever way it was
typed: with spaces or dashes, with 00 for the international prefix, or in the local form with a leading 0, which takes
the company country's calling code.
"""
import re

TYPED = re.compile(r'^\+?[\d\s\-().]{7,24}$')


def normalise(text, calling_code=None):
    """The international form of the typed number, or None when it is not a mobile number."""
    text = (text or '').strip()
    if not TYPED.match(text):
        return None
    digits = re.sub(r'\D', '', text)
    calling_code = re.sub(r'\D', '', str(calling_code or ''))
    if text.startswith('+'):
        number = digits
    elif digits.startswith('00'):
        number = digits[2:]
    elif digits.startswith('0'):
        if not calling_code:
            return None
        number = calling_code + digits[1:]
    elif calling_code and digits.startswith(calling_code) and len(digits) >= len(calling_code) + 8:
        number = digits
    elif calling_code:
        number = calling_code + digits
    else:
        return None
    if not 8 <= len(number) <= 15 or number.startswith('0'):
        return None
    return '+' + number


def candidates(text, calling_codes):
    """Every international form the typed text may stand for, one per calling code, without repeats."""
    found = []
    for calling_code in calling_codes or [None]:
        number = normalise(text, calling_code)
        if number and number not in found:
            found.append(number)
    return found


def is_mobile_login(login):
    return bool(login) and login.startswith('+') and normalise(login) == login


def mask(login):
    """The number with its middle hidden, for audit records and messages: +97150•••••67."""
    if not is_mobile_login(login):
        return login
    return login[:6] + '•' * (len(login) - 8) + login[-2:]
