"""What the ERP noticed by itself is kept as a code with its values. Everybody then reads it in their own language."""


def told(sentences, notes):
    """One line for each stored [code, {name: value}]. A line that a person typed has the code "typed"."""
    return [values['text'] if code == 'typed' else sentences[code] % values for code, values in notes or ()]
