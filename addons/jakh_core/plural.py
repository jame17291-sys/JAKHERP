"""Count phrases with the right singular, dual and plural forms in English and Arabic.

A translation catalogue holds one wording per message, so it cannot say "1 submittal" and
"2 submittals", let alone Arabic's six forms. The forms follow the Unicode CLDR plural rules:
English has one and other; Arabic has zero, one, two, few (3-10), many (11-99) and other (100-102,
200, ...), each counted on the last two digits. Callers keep both languages' forms side by side and
this module picks one. Numbers stay in Western digits, as on every other JAKH screen.

No framework import: portable tests load this file directly.
"""

ENGLISH_CATEGORIES = ('one', 'other')
ARABIC_CATEGORIES = ('zero', 'one', 'two', 'few', 'many', 'other')


def is_arabic(lang):
    return (lang or '').split('_')[0].split('-')[0].lower() == 'ar'


def plural_category(lang, count):
    """CLDR cardinal category of a whole number ``count`` in ``lang`` (an engine code such as 'ar_001')."""
    count = abs(int(count))
    if not is_arabic(lang):
        return 'one' if count == 1 else 'other'
    if count == 0:
        return 'zero'
    if count == 1:
        return 'one'
    if count == 2:
        return 'two'
    if 3 <= count % 100 <= 10:
        return 'few'
    if 11 <= count % 100 <= 99:
        return 'many'
    return 'other'


def count_phrase(lang, count, forms):
    """Return the phrase for ``count``.

    ``forms`` is ``{'en': {category: text}, 'ar': {category: text}}``; each language needs 'other', and a
    missing category uses 'other' (Arabic zero, for example, reads like 100: "0 طلب استيضاح"). ``{count}``
    in the text is replaced by the number; Arabic one and two usually omit it ("طلب اعتماد واحد", "طلبا اعتماد").
    """
    table = forms['ar' if is_arabic(lang) else 'en']
    text = table.get(plural_category(lang, count)) or table['other']
    return text.replace('{count}', str(int(count)))
