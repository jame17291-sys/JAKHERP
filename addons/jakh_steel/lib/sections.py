"""Steel sections: one spelling for every way a profile is written, and its weight for one metre.

Rolled beams and columns come from the table below. Plates, flats, hollow sections, angles and round bars are worked out from the sizes
in their name. A section that is neither has no weight here, and the caller says so instead of guessing.
"""
import math
import re

DENSITY = 7850.0  # kg for one cubic metre

# name: height, width, web, flange, root radius (mm), kg for one metre as published for the section
ROLLED = {
    'IPE80': (80, 46, 3.8, 5.2, 5, 6.0), 'IPE100': (100, 55, 4.1, 5.7, 7, 8.1), 'IPE120': (120, 64, 4.4, 6.3, 7, 10.4),
    'IPE140': (140, 73, 4.7, 6.9, 7, 12.9), 'IPE160': (160, 82, 5.0, 7.4, 9, 15.8), 'IPE180': (180, 91, 5.3, 8.0, 9, 18.8),
    'IPE200': (200, 100, 5.6, 8.5, 12, 22.4), 'IPE220': (220, 110, 5.9, 9.2, 12, 26.2), 'IPE240': (240, 120, 6.2, 9.8, 15, 30.7),
    'IPE270': (270, 135, 6.6, 10.2, 15, 36.1), 'IPE300': (300, 150, 7.1, 10.7, 15, 42.2), 'IPE330': (330, 160, 7.5, 11.5, 18, 49.1),
    'IPE360': (360, 170, 8.0, 12.7, 18, 57.1), 'IPE400': (400, 180, 8.6, 13.5, 21, 66.3), 'IPE450': (450, 190, 9.4, 14.6, 21, 77.6),
    'IPE500': (500, 200, 10.2, 16.0, 21, 90.7), 'IPE550': (550, 210, 11.1, 17.2, 24, 106.0), 'IPE600': (600, 220, 12.0, 19.0, 24, 122.0),
    'HEA100': (96, 100, 5, 8, 12, 16.7), 'HEA120': (114, 120, 5, 8, 12, 19.9), 'HEA140': (133, 140, 5.5, 8.5, 12, 24.7),
    'HEA160': (152, 160, 6, 9, 15, 30.4), 'HEA180': (171, 180, 6, 9.5, 15, 35.5), 'HEA200': (190, 200, 6.5, 10, 18, 42.3),
    'HEA220': (210, 220, 7, 11, 18, 50.5), 'HEA240': (230, 240, 7.5, 12, 21, 60.3), 'HEA260': (250, 260, 7.5, 12.5, 24, 68.2),
    'HEA280': (270, 280, 8, 13, 24, 76.4), 'HEA300': (290, 300, 8.5, 14, 27, 88.3), 'HEA320': (310, 300, 9, 15.5, 27, 97.6),
    'HEA340': (330, 300, 9.5, 16.5, 27, 105.0), 'HEA360': (350, 300, 10, 17.5, 27, 112.0), 'HEA400': (390, 300, 11, 19, 27, 125.0),
    'HEA450': (440, 300, 11.5, 21, 27, 140.0), 'HEA500': (490, 300, 12, 23, 27, 155.0), 'HEA550': (540, 300, 12.5, 24, 27, 166.0),
    'HEA600': (590, 300, 13, 25, 27, 178.0),
    'HEB100': (100, 100, 6, 10, 12, 20.4), 'HEB120': (120, 120, 6.5, 11, 12, 26.7), 'HEB140': (140, 140, 7, 12, 12, 33.7),
    'HEB160': (160, 160, 8, 13, 15, 42.6), 'HEB180': (180, 180, 8.5, 14, 15, 51.2), 'HEB200': (200, 200, 9, 15, 18, 61.3),
    'HEB220': (220, 220, 9.5, 16, 18, 71.5), 'HEB240': (240, 240, 10, 17, 21, 83.2), 'HEB260': (260, 260, 10, 17.5, 24, 93.0),
    'HEB280': (280, 280, 10.5, 18, 24, 103.0), 'HEB300': (300, 300, 11, 19, 27, 117.0), 'HEB320': (320, 300, 11.5, 20.5, 27, 127.0),
    'HEB340': (340, 300, 12, 21.5, 27, 134.0), 'HEB360': (360, 300, 12.5, 22.5, 27, 142.0), 'HEB400': (400, 300, 13.5, 24, 27, 155.0),
    'HEB450': (450, 300, 14, 26, 27, 171.0), 'HEB500': (500, 300, 14.5, 28, 27, 187.0), 'HEB550': (550, 300, 15, 29, 27, 199.0),
    'HEB600': (600, 300, 15.5, 30, 27, 212.0),
    'UB203*133*25': (203.2, 133.2, 5.7, 7.8, 7.6, 25.1), 'UB203*133*30': (206.8, 133.9, 6.4, 9.6, 7.6, 30.0),
    'UB254*146*31': (251.4, 146.1, 6.0, 8.6, 7.6, 31.1), 'UB254*146*37': (256.0, 146.4, 6.3, 10.9, 7.6, 37.0),
    'UB305*165*40': (303.4, 165.0, 6.0, 10.2, 8.9, 40.3), 'UB305*165*46': (306.6, 165.7, 6.7, 11.8, 8.9, 46.1),
    'UB356*171*51': (355.0, 171.5, 7.4, 11.5, 10.2, 51.0), 'UB356*171*57': (358.0, 172.2, 8.1, 13.0, 10.2, 57.0),
    'UB406*178*60': (406.4, 177.9, 7.9, 12.8, 10.2, 60.1), 'UB406*178*74': (412.8, 179.5, 9.5, 16.0, 10.2, 74.2),
    'UB457*191*67': (453.4, 189.9, 8.5, 12.7, 10.2, 67.1), 'UB457*191*82': (460.0, 191.3, 9.9, 16.0, 10.2, 82.0),
    'UB533*210*82': (528.3, 208.8, 9.6, 13.2, 12.7, 82.2), 'UB533*210*101': (536.7, 210.0, 10.8, 17.4, 12.7, 101.0),
    'UB610*229*113': (607.6, 228.2, 11.1, 17.3, 12.7, 113.0), 'UB610*229*125': (612.2, 229.0, 11.9, 19.6, 12.7, 125.1),
    'UC152*152*23': (152.4, 152.2, 5.8, 6.8, 7.6, 23.0), 'UC152*152*30': (157.6, 152.9, 6.5, 9.4, 7.6, 30.0),
    'UC152*152*37': (161.8, 154.4, 8.0, 11.5, 7.6, 37.0), 'UC203*203*46': (203.2, 203.6, 7.2, 11.0, 10.2, 46.1),
    'UC203*203*60': (209.6, 205.8, 9.4, 14.2, 10.2, 60.0), 'UC203*203*71': (215.8, 206.4, 10.0, 17.3, 10.2, 71.0),
    'UC254*254*73': (254.1, 254.6, 8.6, 14.2, 12.7, 73.1), 'UC254*254*89': (260.3, 256.3, 10.3, 17.3, 12.7, 88.9),
    'UC254*254*107': (266.7, 258.8, 12.8, 20.5, 12.7, 107.1), 'UC305*305*97': (307.9, 305.3, 9.9, 15.4, 15.2, 96.9),
    'UC305*305*118': (314.5, 307.4, 12.0, 18.7, 15.2, 117.9), 'UC305*305*137': (320.5, 309.2, 13.8, 21.7, 15.2, 136.9),
}
# Channels, whose name does not say their weight: height, width, web, flange (mm), kg for one metre.
CHANNELS = {
    'UPN80': (80, 45, 6, 8, 8.64), 'UPN100': (100, 50, 6, 8.5, 10.6), 'UPN120': (120, 55, 7, 9, 13.4), 'UPN140': (140, 60, 7, 10, 16.0),
    'UPN160': (160, 65, 7.5, 10.5, 18.8), 'UPN180': (180, 70, 8, 11, 22.0), 'UPN200': (200, 75, 8.5, 11.5, 25.3), 'UPN220': (220, 80, 9, 12.5, 29.4),
    'UPN240': (240, 85, 9.5, 13, 33.2), 'UPN260': (260, 90, 10, 14, 37.9), 'UPN280': (280, 95, 10, 15, 41.8), 'UPN300': (300, 100, 10, 16, 46.2),
    'UPE80': (80, 50, 4, 7, 7.9), 'UPE100': (100, 55, 4.5, 7.5, 9.82), 'UPE120': (120, 60, 5, 8, 12.1), 'UPE140': (140, 65, 5, 9, 14.5),
    'UPE160': (160, 70, 5.5, 9.5, 17.0), 'UPE180': (180, 75, 5.5, 10.5, 19.7), 'UPE200': (200, 80, 6, 11, 22.8), 'UPE220': (220, 85, 6.5, 12, 26.6),
    'UPE240': (240, 90, 7, 12.5, 30.2), 'UPE270': (270, 95, 7.5, 13.5, 35.2), 'UPE300': (300, 100, 9.5, 15, 44.4), 'UPE330': (330, 105, 11, 16, 53.2),
    'UPE360': (360, 110, 12, 17, 61.2), 'UPE400': (400, 115, 13.5, 18, 72.2),
}
# Families whose name ends with the weight of one metre, as in UB254*102*28, W310*28.3 and PFC200*90*30.
WEIGHED = ('UB', 'UC', 'UBP', 'W', 'HP', 'PFC', 'WB', 'WC')
POUND_FOOT = 1.48816  # kg for one metre, in one pound for one foot
PLATES = ('PLATE', 'PLT', 'PL', 'FLT', 'FPL', 'FL', 'BL', 'FB', 'STRIP')
BOXES = ('RHS', 'SHS', 'CFRHS', 'CFSHS', 'HFRHS', 'HFSHS', 'TUBE')
PIPES = ('CHS', 'CFCHS', 'HFCHS', 'PIPE', 'PIP', 'ROR', 'RO')
ROUNDS = ('ROD', 'RND', 'RD', 'RB', 'D')
_SPLIT = re.compile(r'^([A-Z]+)([\d.*]+)([A-Z]*)$')


def normalise(name):
    """One spelling: 'HE 200 A' and 'hea200' are HEA200, '406x178x60 UB' is UB406*178*60."""
    text = re.sub(r'\s+', '', str(name or '').upper()).replace('×', '*').replace(',', '.')
    text = re.sub(r'(?<=\d)X(?=\d)', '*', text.rsplit(':', 1)[-1])
    text = re.sub(r'\d+\.\d+', lambda size: '%g' % float(size[0]), text)  # SHS90*90*5.0 is SHS90*90*5.
    text = re.sub(r'^UNP(?=\d)', 'UPN', text)
    text = re.sub(r'^Ø(?=[\d.]+\*)', 'CHS', text).replace('Ø', 'D')
    found = re.match(r'^(\d+)(UB|UC|WB|WC|PFC)([\d.]+)$', text)
    if found:
        text = '%s%s*%s' % (found[2], found[1], found[3])
    found = re.match(r'^HE(\d+)([AB])$', text)
    if found:
        return 'HE%s%s' % (found[2], found[1])
    found = re.match(r'^([\d.*]+)(UKB|UKC|UB|UC|RHS|SHS|CHS|L)$', text)
    if found:
        text = found[2] + found[1]
    return re.sub(r'^UK([BC])(?=\d)', r'U\1', text)


def parts(name):
    """(letters, [sizes]) of a profile name, or (name, []) when it holds no plain sizes."""
    text = normalise(name)
    found = _SPLIT.match(text)
    if not found or found[3]:
        return text, []
    try:
        return found[1], [float(size) for size in found[2].split('*') if size]
    except ValueError:
        return text, []


def kind(name):
    """'sheet' for a plate that is cut from sheets, 'bar' for everything that is sawn to length."""
    return 'sheet' if parts(name)[0] in PLATES else 'bar'


def plate_sizes(name):
    """(thickness, width) of a plate. A name may give them in either order; the smaller one is the thickness."""
    letters, sizes = parts(name)
    if letters not in PLATES or not sizes:
        return 0.0, 0.0
    return (min(sizes[:2]), max(sizes[:2])) if len(sizes) > 1 else (sizes[0], 0.0)


def area_and_surface(name):
    """(mm² of steel, mm of outline) of a section, or (0, 0) when it is not known."""
    text = normalise(name)
    if text in ROLLED:
        high, wide, web, flange, root, _kg = ROLLED[text]
        return (2 * wide * flange + (high - 2 * flange) * web + (4 - math.pi) * root ** 2,
                2 * high + 4 * wide - 2 * web - (8 - 2 * math.pi) * root)
    if text in CHANNELS:
        high, wide, web, flange, _kg = CHANNELS[text]
        return 2 * wide * flange + (high - 2 * flange) * web, 2 * high + 4 * wide - 2 * web
    letters, size = parts(text)
    if letters in PLATES and len(size) > 1:
        return size[0] * size[1], 2 * (size[0] + size[1])
    if letters in BOXES and len(size) in (2, 3):
        high, wide, wall = size if len(size) == 3 else (size[0], size[0], size[1])
        if 0 < 2 * wall < min(high, wide):
            # Outside corner of cold-formed hollow sections: 2, 2.5 or 3 times the wall.
            outside = wall * (2 if wall <= 6 else 2.5 if wall <= 10 else 3)
            inside = outside - wall
            return (2 * wall * (high + wide - 2 * wall) - (4 - math.pi) * (outside ** 2 - inside ** 2),
                    2 * (high + wide) - (8 - 2 * math.pi) * outside)
    if letters in PIPES and len(size) == 2 and 0 < 2 * size[1] < size[0]:
        return math.pi * (size[0] - size[1]) * size[1], math.pi * size[0]
    if letters == 'L' and len(size) in (2, 3):
        one, two, thick = size if len(size) == 3 else (size[0], size[0], size[1])
        if 0 < thick < min(one, two):
            return thick * (one + two - thick), 2 * (one + two)
    if letters in ROUNDS and len(size) == 1:
        return math.pi * size[0] ** 2 / 4, math.pi * size[0]
    return 0.0, 0.0


def metre_weight(name):
    """kg for one metre, or 0 when the section is not known."""
    text = normalise(name)
    if text in ROLLED:
        return ROLLED[text][5]
    if text in CHANNELS:
        return CHANNELS[text][4]
    letters, size = parts(text)
    # PFC250*90 gives a width where PFC200*90*30 gives a weight.
    if letters in WEIGHED and len(size) > (2 if letters == 'PFC' else 1):
        # American names give the height in inches and pounds for one foot (W21X44); metric ones millimetres and kilograms (W310X28.3).
        return round(size[-1] * (POUND_FOOT if letters in ('W', 'HP') and size[0] <= 44 else 1), 3)
    return round(area_and_surface(text)[0] * DENSITY / 1e6, 3)


def metre_surface(name):
    """m² to paint on one metre, or 0 when the section is not known."""
    return round(area_and_surface(name)[1] / 1000, 4)


def piece_weight(name, length_mm, width_mm=0.0):
    """kg of one piece. A plate whose name gives only its thickness needs its width."""
    thick, wide = plate_sizes(name)
    if thick and not wide:
        return round(thick * width_mm * length_mm * DENSITY / 1e9, 3)
    return round(metre_weight(name) * length_mm / 1000, 3)
