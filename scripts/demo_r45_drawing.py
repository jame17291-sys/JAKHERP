"""Pictures for the demonstration data (release R45, 18 November 2026), drawn here with Pillow.

The owner asked for pictures of every employee and every product in the demonstration companies, "and anything else
that can take a picture". Nothing is downloaded and no image service is used: every picture is drawn by the functions
below from simple shapes. There are no real faces, no real company logos and no text, so the same picture reads the
same on English and Arabic pages.

- portrait(): an illustrated head and shoulders. Site roles wear a hard hat (its colour follows the role) and a
  high-visibility vest; office roles a jacket or blouse. Skin tone, hair, beard, glasses and colours vary.
- product(): a clean illustration of the item on a soft tile (materials, plant hire, services, expense categories).
- logo(): a simple geometric mark for a fictional company.
- vehicle(): the type of vehicle (pickup, bus, tanker, truck, van, car) on a badge, for the fictional vehicle makes.
- make_icon(): one neutral car badge that replaces the engine's car-maker logos (no trademarks).
- scene(): a wide site backdrop for a survey.

Every function is deterministic: the same arguments give the same bytes (the choices come from a SHA-256 of the
arguments, never from the clock or the process). Pictures are 512 x 512 PNG with a reduced palette, well under 60 KB.
This module imports nothing from the ERP, so it can be tested on its own.
"""
import hashlib
import io
import math
import random

from PIL import Image, ImageDraw

SIZE = 512                 # stored size; the ERP derives its 256 and 128 pixel copies from it
SCALE = 2                  # drawn at twice the size, then reduced, for smooth edges
CANVAS = SIZE * SCALE
COLOURS = 64               # palette after reduction: flat pictures stay small
LIMIT = 60 * 1024          # the size every picture must stay under

# ------------------------------------------------------------------ helpers


def chooser(*parts):
    """A random generator seeded only by ``parts``: the same parts always make the same choices."""
    digest = hashlib.sha256('\x1f'.join(str(part) for part in parts).encode('utf-8')).digest()
    return random.Random(int.from_bytes(digest[:8], 'big'))


def rgb(colour):
    colour = colour.lstrip('#')
    return tuple(int(colour[index:index + 2], 16) for index in (0, 2, 4))


def mix(first, second, amount):
    """``first`` moved ``amount`` (0..1) of the way to ``second``."""
    one, two = rgb(first), rgb(second)
    return '#%02X%02X%02X' % tuple(round(a + (b - a) * amount) for a, b in zip(one, two))


def darker(colour, amount=0.18):
    return mix(colour, '#000000', amount)


def lighter(colour, amount=0.35):
    return mix(colour, '#FFFFFF', amount)


def canvas(background):
    image = Image.new('RGB', (CANVAS, CANVAS), background)
    return image, ImageDraw.Draw(image)


def finish(image, size=SIZE):
    """Reduce to the stored size and a fixed palette; PNG without metadata, so the bytes depend on the drawing only."""
    small = image.resize((size, size), Image.Resampling.LANCZOS)
    flat = small.quantize(colors=COLOURS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    out = io.BytesIO()
    flat.save(out, 'PNG', optimize=True)
    return out.getvalue()


def box(cx, cy, width, height):
    return (cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2)


def polygon(draw, points, fill):
    draw.polygon([(round(x), round(y)) for x, y in points], fill=fill)


def rounded(draw, bounds, radius, fill, outline=None, width=0):
    draw.rounded_rectangle([round(value) for value in bounds], radius=round(radius), fill=fill, outline=outline, width=width)


def ellipse(draw, bounds, fill, outline=None, width=0):
    draw.ellipse([round(value) for value in bounds], fill=fill, outline=outline, width=width)


def shadow(draw, cx, cy, width, height, colour):
    ellipse(draw, box(cx, cy, width, height), mix(colour, '#000000', 0.12))


def tile(rng, palette):
    """A soft square tile with a lighter disc behind the subject."""
    background = rng.choice(palette)
    image, draw = canvas(background)
    ellipse(draw, box(CANVAS / 2, CANVAS / 2, CANVAS * 0.84, CANVAS * 0.84), lighter(background, 0.45))
    return image, draw, background

# ------------------------------------------------------------------ portraits


SKIN = ('#F5D6C1', '#EDC3A0', '#E0B08A', '#D09C74', '#BC8660', '#A1704A', '#87593A', '#6B452D', '#563826')
HAIR = ('#1E1A19', '#2B2220', '#3A2A20', '#4B3527', '#5E4130', '#76563B', '#8F6E4E', '#B8B1A8', '#D3CEC7')
GREY_HAIR = ('#B8B1A8', '#D3CEC7')
PORTRAIT_BACKGROUNDS = ('#DCE7F3', '#E5DFF1', '#F3E3D5', '#DCEEE4', '#F1E8C9', '#DCEBEB', '#F0DCE2', '#E3E8D5', '#E9E4DA')
JACKETS = ('#22324A', '#2F3B45', '#4A4F57', '#5A4636', '#1F4D4A', '#3D2F4F', '#6B2F36', '#38506B')
SHIRTS = ('#FFFFFF', '#EAF2FB', '#F6F0E6', '#E8EEF0', '#FBEFF0')
TIES = ('#8E2F3C', '#1F3B66', '#2E5E4E', '#6A4C93', '#B5651D')
BLOUSES = ('#3E6E8E', '#8E4A62', '#4F7A5A', '#B07A3A', '#6C5B9E', '#2F5D73', '#A4553F', '#5B6770')
SCARVES = ('#2F3E56', '#6B3B4E', '#4B5D52', '#3E4A6B', '#7A4E66', '#585F69', '#1F4D4A', '#5B4B8A', '#22324A')
WORK_SHIRTS = ('#2E4A6B', '#3D5A80', '#4A5A6A', '#5B6B4E', '#3B3F46')
# Hard hat colours on UAE sites: white for managers and engineers, yellow for supervisors and foremen, blue for
# technical trades and operators, green for safety staff, orange for the other site crew.
HATS = {'white': '#F3F3F0', 'yellow': '#F2C12E', 'blue': '#2D6CB0', 'green': '#3A9653', 'orange': '#EE8424'}
VESTS = ('#D9E33B', '#F07B1D')
STRIPE = '#E3E7EA'


def portrait(seed, *, gender=None, hat=None, grey=False):
    """An illustrated head and shoulders for ``seed`` (a stable name). ``gender`` is 'male', 'female' or None (neutral
    choices); ``hat`` is a key of HATS for site roles (with a high-visibility vest), or None for office roles."""
    rng = chooser('portrait', seed, gender, hat, grey)
    image, draw = canvas(rng.choice(PORTRAIT_BACKGROUNDS))
    S = CANVAS
    cx = S / 2
    skin = rng.choice(SKIN)
    skin_shadow = darker(skin, 0.14)
    hair = rng.choice(GREY_HAIR) if grey else rng.choice(HAIR[:7])
    female = gender == 'female'
    male = gender == 'male'
    covered = female and hat is None and rng.random() < 0.4       # a headscarf
    if female:
        style = rng.choice(('long', 'long', 'bob', 'bun')) if not covered else 'scarf'
    elif male:
        style = rng.choice(('short', 'short', 'side', 'buzz', 'curly', 'side'))
    else:
        style = rng.choice(('short', 'side', 'bob'))
    beard = male and rng.random() < 0.45
    moustache = male and not beard and rng.random() < 0.25
    glasses = rng.random() < 0.28
    head = (cx - 170, 0.245 * S, cx + 170, 0.655 * S)            # face oval
    head_cy = (head[1] + head[3]) / 2

    # Back hair (long styles, headscarf) goes behind the shoulders' top and the neck.
    scarf = rng.choice(SCARVES) if covered else None
    if style == 'long':
        rounded(draw, (cx - 215, 0.25 * S, cx + 215, 0.80 * S), 150, hair)
    elif style == 'bob':
        rounded(draw, (cx - 205, 0.24 * S, cx + 205, 0.635 * S), 140, hair)
    if covered:
        ellipse(draw, (cx - 230, 0.19 * S, cx + 230, 0.74 * S), scarf)
        polygon(draw, [(cx - 230, 0.47 * S), (cx + 230, 0.47 * S), (cx + 300, 0.86 * S), (cx - 300, 0.86 * S)], scarf)

    # Shoulders and clothing.
    torso = (cx - 390, 0.735 * S, cx + 390, 1.42 * S)
    if hat:
        shirt = rng.choice(WORK_SHIRTS)
        ellipse(draw, torso, shirt)
    elif female and not covered and rng.random() < 0.5:
        shirt = rng.choice(BLOUSES)
        ellipse(draw, torso, shirt)
    else:
        shirt = rng.choice(JACKETS)
        ellipse(draw, torso, shirt)
    if covered:
        polygon(draw, [(cx - 300, 0.80 * S), (cx + 300, 0.80 * S), (cx + 330, 0.92 * S), (cx - 330, 0.92 * S)], scarf)
        ellipse(draw, (cx - 330, 0.78 * S, cx + 330, 0.98 * S), scarf)

    # Neck (in shadow under the chin), collar and clothing details.
    if not covered:
        rounded(draw, (cx - 62, 0.56 * S, cx + 62, 0.78 * S), 40, skin_shadow)
    if hat:
        vest = rng.choice(VESTS)
        polygon(draw, [(cx - 330, 0.80 * S), (cx - 70, 0.745 * S), (cx - 10, 0.92 * S), (cx - 30, S), (cx - 390, S)], vest)
        polygon(draw, [(cx + 330, 0.80 * S), (cx + 70, 0.745 * S), (cx + 10, 0.92 * S), (cx + 30, S), (cx + 390, S)], vest)
        for top in (0.885, 0.945):
            polygon(draw, [(cx - 372, top * S), (cx - 26, top * S), (cx - 24, (top + 0.028) * S), (cx - 380, (top + 0.028) * S)], STRIPE)
            polygon(draw, [(cx + 372, top * S), (cx + 26, top * S), (cx + 24, (top + 0.028) * S), (cx + 380, (top + 0.028) * S)], STRIPE)
        polygon(draw, [(cx - 70, 0.745 * S), (cx - 95, 0.74 * S), (cx - 40, 0.80 * S)], darker(shirt, 0.2))
        polygon(draw, [(cx + 70, 0.745 * S), (cx + 95, 0.74 * S), (cx + 40, 0.80 * S)], darker(shirt, 0.2))
    elif shirt in JACKETS:
        inner = rng.choice(SHIRTS)
        polygon(draw, [(cx - 95, 0.745 * S), (cx + 95, 0.745 * S), (cx + 18, S), (cx - 18, S)], inner)
        polygon(draw, [(cx - 70, 0.735 * S), (cx - 4, 0.80 * S), (cx - 70, 0.82 * S), (cx - 108, 0.76 * S)], inner)
        polygon(draw, [(cx + 70, 0.735 * S), (cx + 4, 0.80 * S), (cx + 70, 0.82 * S), (cx + 108, 0.76 * S)], inner)
        if male and rng.random() < 0.6:
            tie = rng.choice(TIES)
            polygon(draw, [(cx - 20, 0.80 * S), (cx + 20, 0.80 * S), (cx + 30, 0.95 * S), (cx, S), (cx - 30, 0.95 * S)], tie)
            polygon(draw, [(cx - 26, 0.775 * S), (cx + 26, 0.775 * S), (cx + 18, 0.81 * S), (cx - 18, 0.81 * S)], darker(tie))
        lapel = darker(shirt, 0.25)
        polygon(draw, [(cx - 100, 0.755 * S), (cx - 30, 0.93 * S), (cx - 150, 0.84 * S)], lapel)
        polygon(draw, [(cx + 100, 0.755 * S), (cx + 30, 0.93 * S), (cx + 150, 0.84 * S)], lapel)
    elif not covered:
        neckline = skin_shadow
        polygon(draw, [(cx - 80, 0.745 * S), (cx + 80, 0.745 * S), (cx, 0.85 * S)], neckline)
        if rng.random() < 0.5:
            ellipse(draw, box(cx, 0.80 * S, 30, 30), lighter(shirt, 0.6))     # a pendant

    # Ears, face, cheeks.
    if not covered and style not in ('long',):
        ellipse(draw, (head[0] - 26, head_cy - 30, head[0] + 30, head_cy + 62), skin)
        ellipse(draw, (head[2] - 30, head_cy - 30, head[2] + 26, head_cy + 62), skin)
    if covered:
        ellipse(draw, (cx - 150, 0.27 * S, cx + 150, 0.645 * S), skin)
    else:
        ellipse(draw, head, skin)
    blush = mix(skin, '#E86A6A', 0.18)
    ellipse(draw, box(cx - 98, 0.535 * S, 62, 34), blush)
    ellipse(draw, box(cx + 98, 0.535 * S, 62, 34), blush)

    # Hair on top of the head.
    top = (head[0] - 14, head[1] - 22, head[2] + 14, head[3] - 40)
    if style in ('short', 'side', 'curly', 'bob', 'long', 'bun') and not hat:
        draw.chord([round(v) for v in top], 180, 360, fill=hair)
        polygon(draw, [(head[0] - 6, head_cy - 52), (head[0] + 30, head_cy - 120), (head[0] + 34, head_cy - 6)], hair)
        polygon(draw, [(head[2] + 6, head_cy - 52), (head[2] - 30, head_cy - 120), (head[2] - 34, head_cy - 6)], hair)
        if style == 'side':
            polygon(draw, [(head[0] + 10, head_cy - 120), (cx + 40, head[1] - 10), (head[2] - 30, head_cy - 140),
                           (cx + 60, head_cy - 130), (head[0] + 60, head_cy - 92)], hair)
        elif style in ('long', 'bob'):
            polygon(draw, [(cx - 6, head[1] - 4), (head[0] + 20, head_cy - 70), (head[0] + 4, head_cy - 30)], hair)
            polygon(draw, [(cx + 6, head[1] - 4), (head[2] - 20, head_cy - 70), (head[2] - 4, head_cy - 30)], hair)
        elif style == 'curly':
            for index in range(11):
                angle = math.pi + math.pi * index / 10
                px = cx + 190 * math.cos(angle)
                py = head_cy - 40 + 175 * math.sin(angle)
                ellipse(draw, box(px, py, 92, 92), hair)
        elif style == 'bun':
            ellipse(draw, box(cx, head[1] - 40, 140, 120), hair)
    elif style == 'buzz' and not hat:
        draw.chord([round(v) for v in (head[0] - 4, head[1] - 8, head[2] + 4, head[3] - 70)], 180, 360, fill=mix(hair, skin, 0.35))
    if covered:
        draw.arc([round(v) for v in (cx - 160, 0.255 * S, cx + 160, 0.66 * S)], 180, 360, fill=darker(scarf, 0.2), width=16)

    # Eyebrows, eyes, nose, mouth.
    brow = darker(hair, 0.1) if not grey else '#8A8178'
    eye_y = 0.462 * S
    for side in (-1, 1):
        ex = cx + side * 64
        polygon(draw, [(ex - 40, eye_y - 50), (ex + 40, eye_y - 56 + side * 0), (ex + 40, eye_y - 42), (ex - 40, eye_y - 36)], brow)
        ellipse(draw, box(ex, eye_y, 34, 40), '#2A211F')
        ellipse(draw, box(ex + 7, eye_y - 8, 10, 10), '#FFFFFF')
    draw.arc([round(v) for v in (cx - 22, 0.47 * S, cx + 22, 0.535 * S)], 30, 150, fill=skin_shadow, width=9)
    mouth_y = 0.578 * S
    if beard:
        # The beard follows the jaw from one ear to the other, below the cheeks and around the mouth.
        rx, ry = (head[2] - head[0]) / 2 + 4, (head[3] - head[1]) / 2 + 10
        top = [(head[0] + 2, head_cy - 6), (head[0] + 26, head_cy + 70), (cx - 96, mouth_y - 30), (cx - 50, mouth_y - 40),
               (cx + 50, mouth_y - 40), (cx + 96, mouth_y - 30), (head[2] - 26, head_cy + 70), (head[2] - 2, head_cy - 6)]
        jaw = [(cx + rx * math.cos(math.radians(angle)), head_cy + 10 + ry * math.sin(math.radians(angle))) for angle in range(0, 181, 6)]
        polygon(draw, top + jaw, hair)
    if beard or moustache:
        rounded(draw, (cx - 62, mouth_y - 34, cx + 62, mouth_y - 4), 16, hair)
    lips = mix(skin, '#9E3B3B', 0.55)
    draw.chord([round(v) for v in (cx - 46, mouth_y - 26, cx + 46, mouth_y + 26)], 0, 180, fill=lips)
    if rng.random() < 0.6:
        draw.chord([round(v) for v in (cx - 36, mouth_y - 18, cx + 36, mouth_y + 8)], 0, 180, fill='#FFFFFF')

    if glasses:
        frame = rng.choice(('#2A2A2A', '#5A3E2B', '#3B4B66'))
        for side in (-1, 1):
            ex = cx + side * 64
            rounded(draw, box(ex, eye_y + 2, 96, 72), 22, None, frame, 9)
        draw.line([round(cx - 16), round(eye_y - 6), round(cx + 16), round(eye_y - 6)], fill=frame, width=9)

    if hat:
        colour = HATS[hat]
        dome = (cx - 196, 0.165 * S, cx + 196, 0.50 * S)
        draw.chord([round(v) for v in dome], 180, 360, fill=colour)
        rounded(draw, (cx - 228, 0.315 * S, cx + 228, 0.352 * S), 18, darker(colour, 0.12))
        rounded(draw, (cx - 22, 0.172 * S, cx + 22, 0.318 * S), 18, lighter(colour, 0.25) if hat != 'white' else darker(colour, 0.07))
        ellipse(draw, box(cx - 100, 0.255 * S, 60, 40), lighter(colour, 0.35))
    return finish(image)

# ------------------------------------------------------------------ products

PRODUCT_BACKGROUNDS = ('#E6EEF5', '#EEF0E6', '#F3ECE3', '#E7F0EC', '#EFE9F3', '#F2EEE1', '#E5EDEF')
STEEL = '#8C98A4'
ZOOM_MARGIN = 0.08          # products are drawn on the full tile and shown 16% closer
CONCRETE = '#B8B5AE'


def product(motif, seed=''):
    """A clean illustration of ``motif`` (a key of MOTIFS) on a soft tile; ``seed`` varies the tile colour only."""
    if motif not in MOTIFS:
        motif = 'box'
    rng = chooser('product', motif, seed)
    image, draw, background = tile(rng, PRODUCT_BACKGROUNDS)
    MOTIFS[motif](draw, rng, background)
    # Closer in: the item fills the small kanban picture.
    return finish(image.crop((round(CANVAS * ZOOM_MARGIN), round(CANVAS * ZOOM_MARGIN),
                              round(CANVAS * (1 - ZOOM_MARGIN)), round(CANVAS * (1 - ZOOM_MARGIN)))))


def _rebar(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.76 * S, 0.66 * S, 0.07 * S, background)
    colour = rng.choice(('#7A5A48', '#6E625A', '#7F6A5A'))
    for index in range(5):
        y = 0.40 * S + index * 0.06 * S
        x0, x1 = 0.17 * S + index * 6, 0.83 * S - index * 6
        rounded(draw, (x0, y - 16, x1, y + 16), 16, colour)
        for rib in range(14):
            rx = x0 + 20 + rib * (x1 - x0 - 40) / 13
            polygon(draw, [(rx - 6, y - 16), (rx + 4, y - 16), (rx + 10, y + 16), (rx, y + 16)], darker(colour, 0.25))
    rounded(draw, (0.33 * S, 0.36 * S, 0.37 * S, 0.70 * S), 10, '#3C3F44')
    rounded(draw, (0.63 * S, 0.36 * S, 0.67 * S, 0.70 * S), 10, '#3C3F44')


def _cement(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.56 * S, 0.07 * S, background)
    bag = rng.choice(('#E9E2D0', '#DCD6C8', '#EDE6D6'))
    polygon(draw, [(0.27 * S, 0.24 * S), (0.73 * S, 0.24 * S), (0.77 * S, 0.80 * S), (0.23 * S, 0.80 * S)], bag)
    rounded(draw, (0.25 * S, 0.21 * S, 0.75 * S, 0.29 * S), 30, darker(bag, 0.08))
    band = rng.choice(('#2F6FA5', '#3E8E5E', '#C0392B', '#5A4B8A'))
    rounded(draw, (0.25 * S, 0.47 * S, 0.75 * S, 0.60 * S), 8, band)
    ellipse(draw, box(0.50 * S, 0.385 * S, 0.14 * S, 0.12 * S), band)
    ellipse(draw, box(0.50 * S, 0.385 * S, 0.07 * S, 0.06 * S), bag)
    for x in (0.34, 0.66):
        draw.line([round(x * S), round(0.66 * S), round(x * S), round(0.76 * S)], fill=darker(bag, 0.15), width=8)


def _blocks(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.78 * S, 0.70 * S, 0.07 * S, background)
    colour = rng.choice(('#B7B3AA', '#C6C0B4', '#A9A49B'))
    for row in range(3):
        offset = 0 if row % 2 == 0 else 0.11 * S
        for col in range(3 if row % 2 == 0 else 2):
            x = 0.17 * S + offset + col * 0.22 * S
            y = 0.62 * S - row * 0.15 * S
            rounded(draw, (x, y - 0.07 * S, x + 0.21 * S, y + 0.07 * S), 8, colour)
            rounded(draw, (x + 0.035 * S, y - 0.04 * S, x + 0.09 * S, y + 0.04 * S), 6, darker(colour, 0.22))
            rounded(draw, (x + 0.12 * S, y - 0.04 * S, x + 0.175 * S, y + 0.04 * S), 6, darker(colour, 0.22))


def _bricks(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.79 * S, 0.70 * S, 0.07 * S, background)
    colour = rng.choice(('#B5523B', '#A9483A', '#C0603F'))
    for row in range(5):
        offset = 0 if row % 2 == 0 else 0.07 * S
        for col in range(4 if row % 2 == 0 else 3):
            x = 0.17 * S + offset + col * 0.165 * S
            y = 0.70 * S - row * 0.085 * S
            rounded(draw, (x, y - 0.035 * S, x + 0.155 * S, y + 0.035 * S), 6, colour if (row + col) % 3 else darker(colour, 0.1))


def _concrete(draw, rng, background):
    """A ready-mix truck drum."""
    S = CANVAS
    shadow(draw, S / 2, 0.78 * S, 0.74 * S, 0.06 * S, background)
    body = rng.choice(('#E0E3E6', '#F2F2EE'))
    accent = rng.choice(('#E07B24', '#2E6DA4', '#3B8E5A', '#C63D3D'))
    rounded(draw, (0.14 * S, 0.60 * S, 0.86 * S, 0.68 * S), 12, '#4A4F55')
    rounded(draw, (0.64 * S, 0.40 * S, 0.86 * S, 0.66 * S), 24, accent)
    rounded(draw, (0.69 * S, 0.44 * S, 0.82 * S, 0.53 * S), 10, '#BFD9EA')
    ellipse(draw, (0.15 * S, 0.30 * S, 0.62 * S, 0.62 * S), body)
    for index in range(4):
        x = 0.22 * S + index * 0.10 * S
        polygon(draw, [(x, 0.33 * S), (x + 0.05 * S, 0.33 * S), (x + 0.12 * S, 0.59 * S), (x + 0.07 * S, 0.59 * S)], accent)
    for x in (0.25, 0.47, 0.76):
        ellipse(draw, box(x * S, 0.70 * S, 0.12 * S, 0.12 * S), '#2B2E33')
        ellipse(draw, box(x * S, 0.70 * S, 0.05 * S, 0.05 * S), '#9AA1A8')


def _beam(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.76 * S, 0.66 * S, 0.06 * S, background)
    colour = rng.choice(('#6F7C88', '#7E8A96', '#5F6E7B'))
    face = lighter(colour, 0.25)
    polygon(draw, [(0.18 * S, 0.44 * S), (0.70 * S, 0.30 * S), (0.84 * S, 0.36 * S), (0.32 * S, 0.50 * S)], face)
    polygon(draw, [(0.30 * S, 0.50 * S), (0.36 * S, 0.50 * S), (0.36 * S, 0.66 * S), (0.30 * S, 0.66 * S)], colour)
    polygon(draw, [(0.36 * S, 0.50 * S), (0.80 * S, 0.38 * S), (0.80 * S, 0.54 * S), (0.36 * S, 0.66 * S)], darker(colour, 0.1))
    polygon(draw, [(0.18 * S, 0.62 * S), (0.70 * S, 0.48 * S), (0.84 * S, 0.54 * S), (0.32 * S, 0.68 * S)], face)
    polygon(draw, [(0.18 * S, 0.62 * S), (0.32 * S, 0.68 * S), (0.32 * S, 0.71 * S), (0.18 * S, 0.65 * S)], darker(colour, 0.2))
    polygon(draw, [(0.32 * S, 0.68 * S), (0.84 * S, 0.54 * S), (0.84 * S, 0.57 * S), (0.32 * S, 0.71 * S)], darker(colour, 0.3))


def _pipe(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.76 * S, 0.70 * S, 0.06 * S, background)
    colour = rng.choice(('#3F7FB8', '#9AA3AD', '#E0E2E4', '#4E8D5B', '#D8D2C4'))
    for index, (y, length) in enumerate(((0.62, 0.62), (0.48, 0.56), (0.34, 0.50))):
        x0 = 0.18 * S + index * 0.04 * S
        rounded(draw, (x0, y * S - 0.06 * S, x0 + length * S, y * S + 0.06 * S), 0.06 * S, colour)
        rounded(draw, (x0, y * S - 0.06 * S, x0 + length * S, y * S - 0.03 * S), 0.03 * S, lighter(colour, 0.3))
        ellipse(draw, box(x0 + length * S, y * S, 0.07 * S, 0.12 * S), darker(colour, 0.2))
        ellipse(draw, box(x0 + length * S, y * S, 0.04 * S, 0.08 * S), darker(colour, 0.45))


def _cable(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.60 * S, 0.06 * S, background)
    colour = rng.choice(('#2B2B2B', '#C0392B', '#1F5FA0', '#E1A21B', '#3B8E5A'))
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.62 * S, 0.62 * S), '#C49A6C')
    for ring in range(6):
        size = 0.58 * S - ring * 0.05 * S
        ellipse(draw, box(0.50 * S, 0.50 * S, size, size), None, colour if ring % 2 == 0 else lighter(colour, 0.25), 22)
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.18 * S, 0.18 * S), '#A47B50')
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.08 * S, 0.08 * S), darker(background, 0.05))
    draw.line([round(0.74 * S), round(0.62 * S), round(0.86 * S), round(0.80 * S)], fill=colour, width=22)


def _paint(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.56 * S, 0.06 * S, background)
    colour = rng.choice(('#2E86C1', '#C0392B', '#27AE60', '#F2C12E', '#8E44AD', '#E6E1D6'))
    draw.arc([round(v) for v in (0.30 * S, 0.14 * S, 0.70 * S, 0.50 * S)], 190, 350, fill='#6B7178', width=14)
    rounded(draw, (0.26 * S, 0.30 * S, 0.74 * S, 0.80 * S), 26, '#C9CED3')
    rounded(draw, (0.24 * S, 0.27 * S, 0.76 * S, 0.34 * S), 14, '#AEB4BA')
    rounded(draw, (0.26 * S, 0.44 * S, 0.74 * S, 0.66 * S), 6, colour)
    polygon(draw, [(0.38 * S, 0.27 * S), (0.50 * S, 0.27 * S), (0.48 * S, 0.40 * S), (0.42 * S, 0.40 * S)], colour)
    ellipse(draw, box(0.45 * S, 0.42 * S, 0.06 * S, 0.06 * S), colour)


def _tiles(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.78 * S, 0.66 * S, 0.06 * S, background)
    colour = rng.choice(('#E8E2D6', '#D9CFC0', '#C7D3DC', '#E3D5C3', '#BFC5C9'))
    for index in range(4):
        y = 0.66 * S - index * 0.045 * S
        polygon(draw, [(0.18 * S, y), (0.50 * S, y - 0.12 * S), (0.82 * S, y), (0.50 * S, y + 0.12 * S)], colour if index % 2 else darker(colour, 0.06))
        polygon(draw, [(0.18 * S, y), (0.50 * S, y + 0.12 * S), (0.50 * S, y + 0.14 * S), (0.18 * S, y + 0.02 * S)], darker(colour, 0.25))
        polygon(draw, [(0.50 * S, y + 0.12 * S), (0.82 * S, y), (0.82 * S, y + 0.02 * S), (0.50 * S, y + 0.14 * S)], darker(colour, 0.15))
    top = 0.66 * S - 3 * 0.045 * S
    draw.line([round(0.34 * S), round(top - 0.06 * S), round(0.66 * S), round(top + 0.06 * S)], fill=darker(colour, 0.15), width=5)
    draw.line([round(0.34 * S), round(top + 0.06 * S), round(0.66 * S), round(top - 0.06 * S)], fill=darker(colour, 0.15), width=5)


def _glass(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.56 * S, 0.06 * S, background)
    frame = rng.choice(('#5D6873', '#8A939B', '#3B4249'))
    rounded(draw, (0.26 * S, 0.18 * S, 0.74 * S, 0.80 * S), 10, frame)
    rounded(draw, (0.29 * S, 0.21 * S, 0.71 * S, 0.77 * S), 6, '#BFE0F0')
    polygon(draw, [(0.33 * S, 0.40 * S), (0.45 * S, 0.25 * S), (0.50 * S, 0.25 * S), (0.38 * S, 0.40 * S)], '#E8F5FB')
    polygon(draw, [(0.40 * S, 0.62 * S), (0.62 * S, 0.33 * S), (0.66 * S, 0.33 * S), (0.44 * S, 0.62 * S)], '#E8F5FB')
    rounded(draw, (0.29 * S, 0.48 * S, 0.71 * S, 0.50 * S), 2, frame)


def _timber(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.78 * S, 0.70 * S, 0.06 * S, background)
    wood = rng.choice(('#D2A26B', '#C8955C', '#DDB27E'))
    for index in range(4):
        y = 0.66 * S - index * 0.085 * S
        x0 = 0.16 * S + (index % 2) * 0.04 * S
        rounded(draw, (x0, y - 0.04 * S, x0 + 0.62 * S, y + 0.04 * S), 6, wood if index % 2 else darker(wood, 0.06))
        ellipse(draw, box(x0 + 0.62 * S, y, 0.05 * S, 0.08 * S), lighter(wood, 0.3))
        draw.arc([round(v) for v in box(x0 + 0.62 * S, y, 0.03 * S, 0.05 * S)], 0, 360, fill=darker(wood, 0.2), width=4)
        for grain in range(3):
            gy = y - 0.02 * S + grain * 0.02 * S
            draw.line([round(x0 + 0.06 * S + grain * 30), round(gy), round(x0 + 0.40 * S + grain * 20), round(gy)], fill=darker(wood, 0.15), width=4)


def _plywood(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.78 * S, 0.66 * S, 0.06 * S, background)
    wood = rng.choice(('#D8B07A', '#CFA56E'))
    for index in range(5):
        y = 0.68 * S - index * 0.035 * S
        polygon(draw, [(0.16 * S, y), (0.66 * S, y - 0.14 * S), (0.84 * S, y - 0.06 * S), (0.34 * S, y + 0.08 * S)],
                wood if index < 4 else lighter(wood, 0.15))
        polygon(draw, [(0.16 * S, y), (0.34 * S, y + 0.08 * S), (0.34 * S, y + 0.095 * S), (0.16 * S, y + 0.015 * S)], darker(wood, 0.25))
        polygon(draw, [(0.34 * S, y + 0.08 * S), (0.84 * S, y - 0.06 * S), (0.84 * S, y - 0.045 * S), (0.34 * S, y + 0.095 * S)], darker(wood, 0.15))
    for knot in ((0.48, 0.47), (0.62, 0.45)):
        ellipse(draw, box(knot[0] * S, knot[1] * S, 0.05 * S, 0.025 * S), darker(wood, 0.18))


def _sand(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.76 * S, 0.74 * S, 0.06 * S, background)
    colour = rng.choice(('#D9B97D', '#C9A66B', '#A7A29A', '#8E8A84'))
    draw.chord([round(v) for v in (0.14 * S, 0.34 * S, 0.86 * S, 1.10 * S)], 180, 360, fill=colour)
    draw.chord([round(v) for v in (0.24 * S, 0.40 * S, 0.70 * S, 0.98 * S)], 200, 320, fill=lighter(colour, 0.15))
    local = chooser('sand-grains', colour)
    for _index in range(40):
        x = local.uniform(0.22, 0.78) * S
        y = local.uniform(0.55, 0.71) * S
        ellipse(draw, box(x, y, 12, 10), darker(colour, 0.2))


def _insulation(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.60 * S, 0.06 * S, background)
    colour = rng.choice(('#F2C94C', '#F4A6B7', '#E8E3D3', '#9DC3E6'))
    rounded(draw, (0.22 * S, 0.30 * S, 0.70 * S, 0.76 * S), 20, colour)
    ellipse(draw, (0.58 * S, 0.30 * S, 0.82 * S, 0.76 * S), lighter(colour, 0.2))
    for ring in range(4):
        size = 0.22 * S - ring * 0.05 * S
        ellipse(draw, box(0.70 * S, 0.53 * S, size * 0.55, size * 1.0), None, darker(colour, 0.2), 8)
    rounded(draw, (0.22 * S, 0.48 * S, 0.70 * S, 0.56 * S), 4, '#FFFFFF')


def _membrane(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.62 * S, 0.06 * S, background)
    colour = rng.choice(('#2E2E33', '#3A4A5A', '#5A5F66'))
    polygon(draw, [(0.16 * S, 0.70 * S), (0.56 * S, 0.70 * S), (0.56 * S, 0.76 * S), (0.16 * S, 0.76 * S)], darker(colour, 0.1))
    ellipse(draw, (0.44 * S, 0.30 * S, 0.84 * S, 0.76 * S), colour)
    ellipse(draw, box(0.64 * S, 0.53 * S, 0.12 * S, 0.12 * S), '#C8CDD2')
    draw.arc([round(v) for v in box(0.64 * S, 0.53 * S, 0.30 * S, 0.30 * S)], 200, 340, fill=lighter(colour, 0.3), width=8)
    rounded(draw, (0.16 * S, 0.66 * S, 0.60 * S, 0.70 * S), 4, lighter(colour, 0.2))


def _door(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.50 * S, 0.05 * S, background)
    wood = rng.choice(('#9C6B43', '#B88456', '#E8E4DC', '#5F4B3B'))
    rounded(draw, (0.30 * S, 0.14 * S, 0.70 * S, 0.84 * S), 8, darker(wood, 0.25))
    rounded(draw, (0.33 * S, 0.17 * S, 0.67 * S, 0.84 * S), 6, wood)
    for y0, y1 in ((0.22, 0.46), (0.52, 0.78)):
        rounded(draw, (0.38 * S, y0 * S, 0.62 * S, y1 * S), 6, darker(wood, 0.08))
    ellipse(draw, box(0.62 * S, 0.50 * S, 0.035 * S, 0.035 * S), '#D4AF37')


def _window(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.62 * S, 0.06 * S, background)
    frame = rng.choice(('#E9ECEF', '#5D6873', '#2E3338'))
    rounded(draw, (0.20 * S, 0.20 * S, 0.80 * S, 0.78 * S), 10, frame)
    for x0, x1 in ((0.24, 0.48), (0.52, 0.76)):
        rounded(draw, (x0 * S, 0.24 * S, x1 * S, 0.74 * S), 4, '#BFE0F0')
        polygon(draw, [(x0 * S + 20, 0.42 * S), (x0 * S + 90, 0.30 * S), (x0 * S + 120, 0.30 * S), (x0 * S + 40, 0.44 * S)], '#E8F5FB')
    rounded(draw, (0.18 * S, 0.76 * S, 0.82 * S, 0.80 * S), 6, darker(frame, 0.15))


def _light(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.44 * S, 0.05 * S, background)
    shade = rng.choice(('#2E3338', '#E9ECEF', '#3E6E8E'))
    draw.line([round(0.50 * S), round(0.08 * S), round(0.50 * S), round(0.30 * S)], fill='#4A4F55', width=10)
    draw.chord([round(v) for v in (0.24 * S, 0.28 * S, 0.76 * S, 0.80 * S)], 180, 360, fill=shade)
    rounded(draw, (0.24 * S, 0.52 * S, 0.76 * S, 0.56 * S), 6, darker(shade, 0.2))
    ellipse(draw, box(0.50 * S, 0.58 * S, 0.14 * S, 0.10 * S), '#FFE58A')
    for angle in (60, 90, 120):
        rad = math.radians(angle)
        draw.line([round(0.50 * S + 0.12 * S * math.cos(rad)), round(0.60 * S + 0.12 * S * math.sin(rad)),
                   round(0.50 * S + 0.20 * S * math.cos(rad)), round(0.60 * S + 0.20 * S * math.sin(rad))], fill='#F2C12E', width=12)


def _hvac(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.78 * S, 0.70 * S, 0.06 * S, background)
    body = rng.choice(('#E9ECEF', '#D5DADF'))
    rounded(draw, (0.16 * S, 0.30 * S, 0.84 * S, 0.74 * S), 24, body)
    ellipse(draw, box(0.40 * S, 0.52 * S, 0.34 * S, 0.34 * S), darker(body, 0.15))
    ellipse(draw, box(0.40 * S, 0.52 * S, 0.30 * S, 0.30 * S), '#5D6873')
    for blade in range(3):
        angle = math.radians(blade * 120 + 15)
        ellipse(draw, box(0.40 * S + 0.07 * S * math.cos(angle), 0.52 * S + 0.07 * S * math.sin(angle), 0.11 * S, 0.11 * S), '#AEB6BE')
    ellipse(draw, box(0.40 * S, 0.52 * S, 0.05 * S, 0.05 * S), '#2E3338')
    for row in range(5):
        rounded(draw, (0.64 * S, 0.38 * S + row * 0.06 * S, 0.78 * S, 0.40 * S + row * 0.06 * S), 4, darker(body, 0.2))


def _fitting(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.62 * S, 0.06 * S, background)
    metal = rng.choice(('#C9A227', '#B0B7BE', '#D9822B'))
    rounded(draw, (0.18 * S, 0.46 * S, 0.82 * S, 0.60 * S), 12, metal)
    rounded(draw, (0.43 * S, 0.24 * S, 0.57 * S, 0.53 * S), 12, metal)
    for x in (0.18, 0.74):
        rounded(draw, (x * S, 0.43 * S, (x + 0.08) * S, 0.63 * S), 8, darker(metal, 0.2))
    rounded(draw, (0.40 * S, 0.20 * S, 0.60 * S, 0.27 * S), 8, darker(metal, 0.2))
    rounded(draw, (0.18 * S, 0.48 * S, 0.82 * S, 0.50 * S), 4, lighter(metal, 0.35))


def _sanitary(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.62 * S, 0.06 * S, background)
    white = '#F7F8F9'
    rounded(draw, (0.20 * S, 0.40 * S, 0.80 * S, 0.50 * S), 18, '#DDE3E8')
    draw.chord([round(v) for v in (0.22 * S, 0.24 * S, 0.78 * S, 0.76 * S)], 0, 180, fill=white)
    rounded(draw, (0.20 * S, 0.44 * S, 0.80 * S, 0.52 * S), 16, white)
    draw.chord([round(v) for v in (0.30 * S, 0.34 * S, 0.70 * S, 0.66 * S)], 0, 180, fill='#C7DCE8')
    rounded(draw, (0.47 * S, 0.22 * S, 0.53 * S, 0.44 * S), 8, '#AEB6BE')
    rounded(draw, (0.47 * S, 0.22 * S, 0.62 * S, 0.27 * S), 8, '#AEB6BE')
    rounded(draw, (0.43 * S, 0.74 * S, 0.57 * S, 0.80 * S), 8, '#DDE3E8')


def _safety(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.60 * S, 0.06 * S, background)
    colour = rng.choice(tuple(HATS.values()))
    draw.chord([round(v) for v in (0.20 * S, 0.22 * S, 0.80 * S, 0.86 * S)], 180, 360, fill=colour)
    rounded(draw, (0.14 * S, 0.52 * S, 0.86 * S, 0.60 * S), 22, darker(colour, 0.12))
    rounded(draw, (0.46 * S, 0.23 * S, 0.54 * S, 0.53 * S), 18, lighter(colour, 0.25) if colour != HATS['white'] else darker(colour, 0.07))
    ellipse(draw, box(0.35 * S, 0.38 * S, 0.08 * S, 0.05 * S), lighter(colour, 0.4))


def _vest(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.56 * S, 0.05 * S, background)
    colour = rng.choice(VESTS)
    polygon(draw, [(0.30 * S, 0.18 * S), (0.42 * S, 0.18 * S), (0.50 * S, 0.40 * S), (0.58 * S, 0.18 * S), (0.70 * S, 0.18 * S),
                   (0.74 * S, 0.40 * S), (0.76 * S, 0.84 * S), (0.24 * S, 0.84 * S), (0.26 * S, 0.40 * S)], colour)
    for y in (0.56, 0.68):
        rounded(draw, (0.24 * S, y * S, 0.76 * S, (y + 0.04) * S), 4, STRIPE)
    rounded(draw, (0.49 * S, 0.40 * S, 0.51 * S, 0.84 * S), 2, darker(colour, 0.25))


def _tools(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.62 * S, 0.06 * S, background)
    handle = rng.choice(('#C0392B', '#E07B24', '#2E6DA4', '#2E7D4F'))
    # A spanner and a hammer, crossed.
    polygon(draw, [(0.26 * S, 0.30 * S), (0.32 * S, 0.24 * S), (0.76 * S, 0.68 * S), (0.70 * S, 0.74 * S)], '#9AA3AD')
    ellipse(draw, box(0.27 * S, 0.27 * S, 0.16 * S, 0.16 * S), '#9AA3AD')
    ellipse(draw, box(0.25 * S, 0.25 * S, 0.07 * S, 0.07 * S), darker(background, 0.02))
    ellipse(draw, box(0.74 * S, 0.72 * S, 0.12 * S, 0.12 * S), '#9AA3AD')
    polygon(draw, [(0.68 * S, 0.28 * S), (0.74 * S, 0.34 * S), (0.34 * S, 0.76 * S), (0.28 * S, 0.70 * S)], handle)
    polygon(draw, [(0.56 * S, 0.22 * S), (0.70 * S, 0.14 * S), (0.86 * S, 0.30 * S), (0.78 * S, 0.44 * S)], '#4A4F55')


def _fuel(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.56 * S, 0.05 * S, background)
    colour = rng.choice(('#C0392B', '#2E7D4F', '#E1A21B'))
    rounded(draw, (0.28 * S, 0.26 * S, 0.72 * S, 0.82 * S), 30, colour)
    polygon(draw, [(0.28 * S, 0.36 * S), (0.40 * S, 0.26 * S), (0.28 * S, 0.26 * S)], background)
    rounded(draw, (0.44 * S, 0.20 * S, 0.66 * S, 0.30 * S), 16, darker(colour, 0.2))
    rounded(draw, (0.49 * S, 0.23 * S, 0.61 * S, 0.27 * S), 6, background)
    rounded(draw, (0.28 * S, 0.14 * S, 0.38 * S, 0.30 * S), 10, '#4A4F55')
    draw.line([round(0.36 * S), round(0.44 * S), round(0.64 * S), round(0.72 * S)], fill=darker(colour, 0.2), width=14)
    draw.line([round(0.64 * S), round(0.44 * S), round(0.36 * S), round(0.72 * S)], fill=darker(colour, 0.2), width=14)


def _panel(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.54 * S, 0.05 * S, background)
    body = rng.choice(('#D5DADF', '#BFC6CC'))
    rounded(draw, (0.26 * S, 0.14 * S, 0.74 * S, 0.84 * S), 14, body)
    rounded(draw, (0.30 * S, 0.18 * S, 0.70 * S, 0.80 * S), 8, lighter(body, 0.3))
    for row in range(4):
        for col in range(4):
            rounded(draw, (0.34 * S + col * 0.085 * S, 0.24 * S + row * 0.12 * S, 0.40 * S + col * 0.085 * S, 0.32 * S + row * 0.12 * S), 4,
                    '#3B4249' if (row + col) % 3 else '#2E7D4F')
    polygon(draw, [(0.52 * S, 0.70 * S), (0.46 * S, 0.76 * S), (0.50 * S, 0.76 * S), (0.47 * S, 0.80 * S), (0.55 * S, 0.73 * S), (0.51 * S, 0.73 * S)], '#F2C12E')


def _scaffold(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.66 * S, 0.05 * S, background)
    tube = rng.choice(('#9AA3AD', '#E1A21B', '#3F7FB8'))
    for x in (0.22, 0.50, 0.78):
        rounded(draw, (x * S - 10, 0.14 * S, x * S + 10, 0.84 * S), 8, tube)
    for y in (0.24, 0.47, 0.70):
        rounded(draw, (0.20 * S, y * S - 9, 0.80 * S, y * S + 9), 8, tube)
    draw.line([round(0.22 * S), round(0.70 * S), round(0.50 * S), round(0.47 * S)], fill=darker(tube, 0.15), width=14)
    draw.line([round(0.50 * S), round(0.47 * S), round(0.78 * S), round(0.24 * S)], fill=darker(tube, 0.15), width=14)
    for y in (0.24, 0.47):
        rounded(draw, (0.20 * S, y * S - 26, 0.80 * S, y * S - 10), 4, '#C8955C')


def _barrier(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.74 * S, 0.05 * S, background)
    red, white = '#D64541', '#F7F8F9'
    for x in (0.22, 0.78):
        rounded(draw, (x * S - 16, 0.40 * S, x * S + 16, 0.80 * S), 8, '#4A4F55')
        rounded(draw, (x * S - 70, 0.78 * S, x * S + 70, 0.82 * S), 6, '#4A4F55')
    rounded(draw, (0.14 * S, 0.34 * S, 0.86 * S, 0.48 * S), 10, white)
    for index in range(6):
        x = 0.16 * S + index * 0.125 * S
        polygon(draw, [(x, 0.48 * S), (x + 0.06 * S, 0.34 * S), (x + 0.11 * S, 0.34 * S), (x + 0.05 * S, 0.48 * S)], red)
    rounded(draw, (0.14 * S, 0.54 * S, 0.86 * S, 0.62 * S), 8, red)


def _fence(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.74 * S, 0.05 * S, background)
    colour = rng.choice(('#9AA3AD', '#5E8F5A'))
    left, right, top, bottom = 0.14 * S, 0.86 * S, 0.24 * S, 0.80 * S
    step = 0.08 * S
    # Mesh: lines at 45 degrees, each clipped to the panel.
    offset = -(bottom - top)
    while offset < right - left:
        for direction in (1, -1):
            points = []
            for t in (0.0, 1.0):
                y = top + t * (bottom - top)
                x = left + offset + t * (bottom - top) if direction == 1 else right - offset - t * (bottom - top)
                points.append((x, y))
            (xa, ya), (xb, yb) = points
            # clip the segment to left..right
            if direction == 1:
                if xa < left:
                    ya, xa = ya + (left - xa), left
                if xb > right:
                    yb, xb = yb - (xb - right), right
            else:
                if xa > right:
                    ya, xa = ya + (xa - right), right
                if xb < left:
                    yb, xb = yb - (left - xb), left
            if ya < yb:
                draw.line([round(xa), round(ya), round(xb), round(yb)], fill=colour, width=6)
        offset += step
    rounded(draw, (left, top, right, bottom), 10, None, darker(colour, 0.2), 14)
    for x in (left, right):
        rounded(draw, (x - 14, top - 30, x + 14, bottom + 20), 8, darker(colour, 0.3))


def _excavator(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.80 * S, 0.05 * S, background)
    body = rng.choice(('#F2B41B', '#E8A317', '#F0C419'))
    rounded(draw, (0.14 * S, 0.70 * S, 0.62 * S, 0.80 * S), 0.05 * S, '#3B3F44')
    for x in (0.20, 0.30, 0.40, 0.50, 0.58):
        ellipse(draw, box(x * S, 0.75 * S, 0.06 * S, 0.06 * S), '#6B7178')
    rounded(draw, (0.16 * S, 0.50 * S, 0.58 * S, 0.68 * S), 16, body)
    rounded(draw, (0.36 * S, 0.34 * S, 0.56 * S, 0.60 * S), 14, body)
    rounded(draw, (0.40 * S, 0.38 * S, 0.53 * S, 0.50 * S), 8, '#BFD9EA')
    polygon(draw, [(0.54 * S, 0.50 * S), (0.72 * S, 0.24 * S), (0.77 * S, 0.27 * S), (0.60 * S, 0.56 * S)], darker(body, 0.1))
    polygon(draw, [(0.72 * S, 0.24 * S), (0.86 * S, 0.50 * S), (0.82 * S, 0.53 * S), (0.70 * S, 0.30 * S)], darker(body, 0.1))
    polygon(draw, [(0.78 * S, 0.50 * S), (0.90 * S, 0.50 * S), (0.86 * S, 0.66 * S), (0.76 * S, 0.62 * S)], '#4A4F55')


def _crane(draw, rng, background):
    S = CANVAS
    colour = rng.choice(('#F2B41B', '#E07B24', '#C0392B'))
    shadow(draw, S / 2, 0.86 * S, 0.50 * S, 0.04 * S, background)
    rounded(draw, (0.34 * S, 0.82 * S, 0.66 * S, 0.86 * S), 6, '#4A4F55')
    for y in range(8):
        top = 0.26 * S + y * 0.07 * S
        rounded(draw, (0.45 * S, top, 0.55 * S, top + 0.065 * S), 2, None, colour, 8)
        draw.line([round(0.45 * S), round(top), round(0.55 * S), round(top + 0.065 * S)], fill=colour, width=6)
    rounded(draw, (0.14 * S, 0.20 * S, 0.88 * S, 0.26 * S), 4, colour)
    polygon(draw, [(0.45 * S, 0.20 * S), (0.50 * S, 0.10 * S), (0.55 * S, 0.20 * S)], colour)
    rounded(draw, (0.14 * S, 0.26 * S, 0.24 * S, 0.34 * S), 4, '#6B7178')
    draw.line([round(0.78 * S), round(0.26 * S), round(0.78 * S), round(0.50 * S)], fill='#3B3F44', width=6)
    rounded(draw, (0.75 * S, 0.50 * S, 0.81 * S, 0.54 * S), 4, '#3B3F44')


def _generator(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.74 * S, 0.05 * S, background)
    body = rng.choice(('#2E7D4F', '#E1A21B', '#3F7FB8', '#5D6873'))
    rounded(draw, (0.16 * S, 0.32 * S, 0.84 * S, 0.76 * S), 18, body)
    for row in range(6):
        rounded(draw, (0.22 * S, 0.40 * S + row * 0.05 * S, 0.50 * S, 0.42 * S + row * 0.05 * S), 4, darker(body, 0.25))
    rounded(draw, (0.58 * S, 0.40 * S, 0.78 * S, 0.56 * S), 8, '#2E3338')
    polygon(draw, [(0.69 * S, 0.43 * S), (0.64 * S, 0.49 * S), (0.68 * S, 0.49 * S), (0.65 * S, 0.54 * S), (0.72 * S, 0.47 * S), (0.68 * S, 0.47 * S)], '#F2C12E')
    for x in (0.24, 0.76):
        ellipse(draw, box(x * S, 0.79 * S, 0.08 * S, 0.08 * S), '#2B2E33')


def _mixer(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.62 * S, 0.05 * S, background)
    drum = rng.choice(('#E07B24', '#F2B41B', '#C0392B'))
    draw.line([round(0.30 * S), round(0.62 * S), round(0.22 * S), round(0.80 * S)], fill='#4A4F55', width=14)
    draw.line([round(0.62 * S), round(0.62 * S), round(0.72 * S), round(0.80 * S)], fill='#4A4F55', width=14)
    ellipse(draw, box(0.74 * S, 0.80 * S, 0.10 * S, 0.10 * S), '#2B2E33')
    polygon(draw, [(0.24 * S, 0.30 * S), (0.62 * S, 0.24 * S), (0.70 * S, 0.62 * S), (0.30 * S, 0.66 * S)], drum)
    ellipse(draw, (0.16 * S, 0.24 * S, 0.34 * S, 0.44 * S), darker(drum, 0.2))
    ellipse(draw, (0.19 * S, 0.27 * S, 0.31 * S, 0.41 * S), '#4A4F55')
    for index in range(3):
        draw.line([round(0.36 * S + index * 0.09 * S), round(0.28 * S), round(0.42 * S + index * 0.09 * S), round(0.64 * S)], fill=darker(drum, 0.15), width=10)


def _service(draw, rng, background):
    """Labour and installation services: a hard hat on a spanner."""
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.60 * S, 0.06 * S, background)
    polygon(draw, [(0.24 * S, 0.70 * S), (0.30 * S, 0.76 * S), (0.76 * S, 0.30 * S), (0.70 * S, 0.24 * S)], '#9AA3AD')
    ellipse(draw, box(0.74 * S, 0.27 * S, 0.17 * S, 0.17 * S), '#9AA3AD')
    ellipse(draw, box(0.77 * S, 0.24 * S, 0.08 * S, 0.08 * S), lighter(background, 0.45))
    colour = rng.choice((HATS['yellow'], HATS['white'], HATS['orange']))
    draw.chord([round(v) for v in (0.20 * S, 0.30 * S, 0.70 * S, 0.84 * S)], 180, 360, fill=colour)
    rounded(draw, (0.14 * S, 0.55 * S, 0.76 * S, 0.62 * S), 18, darker(colour, 0.12))
    rounded(draw, (0.42 * S, 0.31 * S, 0.48 * S, 0.56 * S), 14, lighter(colour, 0.25) if colour != HATS['white'] else darker(colour, 0.07))


def _drawing(draw, rng, background):
    """Design, engineering and measured work: a drawing with a set square."""
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.66 * S, 0.05 * S, background)
    rounded(draw, (0.18 * S, 0.20 * S, 0.82 * S, 0.78 * S), 10, '#2F5D8A')
    ink = '#D9E7F3'
    rounded(draw, (0.26 * S, 0.30 * S, 0.60 * S, 0.66 * S), 2, None, ink, 7)
    draw.line([round(0.26 * S), round(0.48 * S), round(0.46 * S), round(0.48 * S)], fill=ink, width=6)
    draw.line([round(0.46 * S), round(0.30 * S), round(0.46 * S), round(0.66 * S)], fill=ink, width=6)
    rounded(draw, (0.50 * S, 0.54 * S, 0.56 * S, 0.66 * S), 2, None, ink, 5)
    polygon(draw, [(0.56 * S, 0.80 * S), (0.86 * S, 0.80 * S), (0.86 * S, 0.50 * S)], '#F2C12E')
    polygon(draw, [(0.66 * S, 0.76 * S), (0.82 * S, 0.76 * S), (0.82 * S, 0.60 * S)], darker(background, 0.02))


def _document(draw, rng, background):
    """Consultancy, permits, insurance and other paperwork: a page with a seal."""
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.54 * S, 0.05 * S, background)
    polygon(draw, [(0.28 * S, 0.14 * S), (0.62 * S, 0.14 * S), (0.74 * S, 0.26 * S), (0.74 * S, 0.84 * S), (0.28 * S, 0.84 * S)], '#FFFFFF')
    polygon(draw, [(0.62 * S, 0.14 * S), (0.74 * S, 0.26 * S), (0.62 * S, 0.26 * S)], '#D5DADF')
    for row in range(6):
        width = 0.36 if row % 3 != 2 else 0.24
        rounded(draw, (0.34 * S, 0.32 * S + row * 0.065 * S, (0.34 + width) * S, 0.345 * S + row * 0.065 * S), 6, '#C3CAD1')
    seal = rng.choice(('#2E6DA4', '#2E7D4F', '#B03A2E'))
    ellipse(draw, box(0.64 * S, 0.74 * S, 0.16 * S, 0.16 * S), seal)
    polygon(draw, [(0.60 * S, 0.80 * S), (0.58 * S, 0.92 * S), (0.63 * S, 0.88 * S), (0.66 * S, 0.92 * S), (0.66 * S, 0.80 * S)], darker(seal, 0.15))


def _subcontract(draw, rng, background):
    """A subcontract or package: a clipboard with ticks."""
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.56 * S, 0.05 * S, background)
    board = rng.choice(('#B88456', '#5D6873', '#2E6DA4'))
    rounded(draw, (0.26 * S, 0.16 * S, 0.74 * S, 0.84 * S), 16, board)
    rounded(draw, (0.30 * S, 0.22 * S, 0.70 * S, 0.80 * S), 6, '#FFFFFF')
    rounded(draw, (0.40 * S, 0.12 * S, 0.60 * S, 0.22 * S), 10, '#AEB6BE')
    for row in range(4):
        y = 0.32 * S + row * 0.11 * S
        draw.line([round(0.34 * S), round(y + 6), round(0.37 * S), round(y + 22), round(0.42 * S), round(y - 8)], fill='#2E7D4F', width=10)
        rounded(draw, (0.46 * S, y, 0.66 * S, y + 0.03 * S), 6, '#C3CAD1')


def _truck(draw, rng, background):
    """Transport, delivery and haulage."""
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.80 * S, 0.05 * S, background)
    _truck_body(draw, rng.choice(('#2E6DA4', '#E07B24', '#2E7D4F', '#C0392B')), 0.70)


def _truck_body(draw, cab, ground, load=True):
    S = CANVAS
    if load:
        rounded(draw, (0.12 * S, (ground - 0.36) * S, 0.62 * S, (ground - 0.06) * S), 10, '#D5DADF')
        rounded(draw, (0.12 * S, (ground - 0.36) * S, 0.62 * S, (ground - 0.32) * S), 6, '#BFC6CC')
    rounded(draw, (0.62 * S, (ground - 0.28) * S, 0.86 * S, (ground - 0.04) * S), 18, cab)
    polygon(draw, [(0.70 * S, (ground - 0.26) * S), (0.82 * S, (ground - 0.26) * S), (0.85 * S, (ground - 0.15) * S), (0.70 * S, (ground - 0.15) * S)], '#BFD9EA')
    rounded(draw, (0.10 * S, (ground - 0.07) * S, 0.88 * S, (ground - 0.02) * S), 8, '#4A4F55')
    for x in (0.22, 0.36, 0.76):
        ellipse(draw, box(x * S, ground * S, 0.12 * S, 0.12 * S), '#2B2E33')
        ellipse(draw, box(x * S, ground * S, 0.05 * S, 0.05 * S), '#9AA1A8')


def _meal(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.66 * S, 0.05 * S, background)
    ellipse(draw, box(0.50 * S, 0.52 * S, 0.56 * S, 0.56 * S), '#FFFFFF')
    ellipse(draw, box(0.50 * S, 0.52 * S, 0.40 * S, 0.40 * S), '#EEF1F3')
    food = rng.choice(('#E07B24', '#3B8E5A', '#C0392B'))
    ellipse(draw, box(0.46 * S, 0.50 * S, 0.16 * S, 0.12 * S), food)
    ellipse(draw, box(0.56 * S, 0.56 * S, 0.12 * S, 0.10 * S), '#F2C12E')
    ellipse(draw, box(0.52 * S, 0.44 * S, 0.10 * S, 0.08 * S), '#3B8E5A')
    rounded(draw, (0.12 * S, 0.30 * S, 0.16 * S, 0.76 * S), 8, '#9AA3AD')
    rounded(draw, (0.84 * S, 0.30 * S, 0.88 * S, 0.76 * S), 8, '#9AA3AD')
    rounded(draw, (0.82 * S, 0.28 * S, 0.88 * S, 0.44 * S), 10, '#9AA3AD')


def _travel(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.56 * S, 0.05 * S, background)
    colour = rng.choice(('#2E6DA4', '#8E4A62', '#2E7D4F', '#5D6873'))
    rounded(draw, (0.40 * S, 0.18 * S, 0.60 * S, 0.30 * S), 14, None, darker(colour, 0.2), 14)
    rounded(draw, (0.24 * S, 0.28 * S, 0.76 * S, 0.80 * S), 30, colour)
    for x in (0.36, 0.64):
        rounded(draw, (x * S - 10, 0.30 * S, x * S + 10, 0.78 * S), 6, darker(colour, 0.18))
    for x in (0.32, 0.68):
        ellipse(draw, box(x * S, 0.84 * S, 0.06 * S, 0.06 * S), '#2B2E33')


def _phone(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.86 * S, 0.40 * S, 0.04 * S, background)
    body = rng.choice(('#2E3338', '#3B4B66', '#5D6873'))
    rounded(draw, (0.34 * S, 0.14 * S, 0.66 * S, 0.84 * S), 40, body)
    rounded(draw, (0.37 * S, 0.20 * S, 0.63 * S, 0.76 * S), 14, '#9FC9E3')
    for row in range(3):
        rounded(draw, (0.41 * S, 0.28 * S + row * 0.14 * S, 0.59 * S, 0.36 * S + row * 0.14 * S), 10, lighter('#9FC9E3', 0.4))
    ellipse(draw, box(0.50 * S, 0.80 * S, 0.05 * S, 0.05 * S), lighter(body, 0.3))
    for ring in (0.16, 0.24):
        draw.arc([round(v) for v in box(0.72 * S, 0.24 * S, ring * S, ring * S)], 300, 60, fill='#2E6DA4', width=10)


def _gift(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.60 * S, 0.05 * S, background)
    colour = rng.choice(('#C0392B', '#2E6DA4', '#8E44AD', '#2E7D4F'))
    rounded(draw, (0.24 * S, 0.40 * S, 0.76 * S, 0.80 * S), 10, colour)
    rounded(draw, (0.20 * S, 0.32 * S, 0.80 * S, 0.44 * S), 10, darker(colour, 0.1))
    ribbon = '#F2C12E'
    rounded(draw, (0.46 * S, 0.32 * S, 0.54 * S, 0.80 * S), 4, ribbon)
    ellipse(draw, box(0.42 * S, 0.27 * S, 0.14 * S, 0.10 * S), None, ribbon, 14)
    ellipse(draw, box(0.58 * S, 0.27 * S, 0.14 * S, 0.10 * S), None, ribbon, 14)


def _car(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.76 * S, 0.80 * S, 0.05 * S, background)
    _car_body(draw, rng.choice(('#2E6DA4', '#C0392B', '#E9ECEF', '#5D6873', '#2E7D4F')), 0.68)


def _car_body(draw, colour, ground):
    S = CANVAS
    polygon(draw, [(0.30 * S, (ground - 0.16) * S), (0.40 * S, (ground - 0.28) * S), (0.64 * S, (ground - 0.28) * S),
                   (0.74 * S, (ground - 0.16) * S)], darker(colour, 0.05))
    polygon(draw, [(0.35 * S, (ground - 0.165) * S), (0.42 * S, (ground - 0.25) * S), (0.51 * S, (ground - 0.25) * S), (0.51 * S, (ground - 0.165) * S)], '#BFD9EA')
    polygon(draw, [(0.54 * S, (ground - 0.165) * S), (0.54 * S, (ground - 0.25) * S), (0.63 * S, (ground - 0.25) * S), (0.69 * S, (ground - 0.165) * S)], '#BFD9EA')
    rounded(draw, (0.14 * S, (ground - 0.17) * S, 0.86 * S, (ground - 0.03) * S), 30, colour)
    rounded(draw, (0.80 * S, (ground - 0.13) * S, 0.86 * S, (ground - 0.09) * S), 6, '#F7E28A')
    for x in (0.28, 0.72):
        ellipse(draw, box(x * S, ground * S - 6, 0.13 * S, 0.13 * S), '#2B2E33')
        ellipse(draw, box(x * S, ground * S - 6, 0.06 * S, 0.06 * S), '#9AA1A8')


def _money(draw, rng, background):
    """Down payments, advances and deposits: banknotes and a coin, no currency sign or text."""
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.66 * S, 0.05 * S, background)
    note = rng.choice(('#7FB685', '#8CB8D8', '#C9B27C'))
    for index in range(3):
        offset = index * 0.035 * S
        rounded(draw, (0.18 * S + offset, 0.34 * S - offset, 0.74 * S + offset, 0.66 * S - offset), 12, darker(note, 0.08 * (2 - index)))
    top = 2 * 0.035 * S
    rounded(draw, (0.22 * S + top, 0.38 * S - top, 0.70 * S + top, 0.62 * S - top), 10, None, darker(note, 0.25), 6)
    ellipse(draw, box(0.53 * S, 0.43 * S, 0.12 * S, 0.12 * S), darker(note, 0.25))
    ellipse(draw, box(0.70 * S, 0.70 * S, 0.20 * S, 0.20 * S), '#E1B12C')
    ellipse(draw, box(0.70 * S, 0.70 * S, 0.14 * S, 0.14 * S), '#F2C94C')


def _clock(draw, rng, background):
    """Hours, time and attendance."""
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.54 * S, 0.05 * S, background)
    rim = rng.choice(('#2E6DA4', '#2E7D4F', '#5D6873'))
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.62 * S, 0.62 * S), rim)
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.52 * S, 0.52 * S), '#FFFFFF')
    for hour in range(12):
        angle = math.radians(hour * 30)
        x, y = 0.50 * S + 0.22 * S * math.sin(angle), 0.50 * S - 0.22 * S * math.cos(angle)
        ellipse(draw, box(x, y, 16, 16), '#3B4249')
    draw.line([round(0.50 * S), round(0.50 * S), round(0.50 * S), round(0.33 * S)], fill='#3B4249', width=16)
    draw.line([round(0.50 * S), round(0.50 * S), round(0.62 * S), round(0.56 * S)], fill='#3B4249', width=12)
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.05 * S, 0.05 * S), '#C0392B')


def _furniture(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.66 * S, 0.05 * S, background)
    wood = rng.choice(('#B88456', '#8C6B4F', '#D8C3A5'))
    rounded(draw, (0.16 * S, 0.40 * S, 0.84 * S, 0.48 * S), 8, wood)
    for x in (0.20, 0.76):
        rounded(draw, (x * S, 0.48 * S, (x + 0.04) * S, 0.80 * S), 6, darker(wood, 0.2))
    rounded(draw, (0.56 * S, 0.48 * S, 0.76 * S, 0.70 * S), 6, darker(wood, 0.08))
    rounded(draw, (0.60 * S, 0.54 * S, 0.72 * S, 0.57 * S), 4, '#D5DADF')
    rounded(draw, (0.28 * S, 0.24 * S, 0.50 * S, 0.40 * S), 8, '#3B4249')
    rounded(draw, (0.30 * S, 0.26 * S, 0.48 * S, 0.37 * S), 6, '#9FC9E3')


def _laptop(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.80 * S, 0.74 * S, 0.05 * S, background)
    body = rng.choice(('#9AA3AD', '#3B4249', '#C3CAD1'))
    rounded(draw, (0.24 * S, 0.24 * S, 0.76 * S, 0.62 * S), 16, body)
    rounded(draw, (0.27 * S, 0.27 * S, 0.73 * S, 0.59 * S), 8, '#2F5D8A')
    polygon(draw, [(0.30 * S, 0.30 * S), (0.42 * S, 0.30 * S), (0.30 * S, 0.44 * S)], '#4C7AA8')
    polygon(draw, [(0.16 * S, 0.70 * S), (0.24 * S, 0.62 * S), (0.76 * S, 0.62 * S), (0.84 * S, 0.70 * S)], lighter(body, 0.2))
    rounded(draw, (0.14 * S, 0.69 * S, 0.86 * S, 0.74 * S), 8, darker(body, 0.15))


def _box(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.66 * S, 0.05 * S, background)
    card = rng.choice(('#C8955C', '#D2A26B', '#BE8A55'))
    polygon(draw, [(0.20 * S, 0.36 * S), (0.50 * S, 0.24 * S), (0.80 * S, 0.36 * S), (0.50 * S, 0.48 * S)], lighter(card, 0.2))
    polygon(draw, [(0.20 * S, 0.36 * S), (0.50 * S, 0.48 * S), (0.50 * S, 0.84 * S), (0.20 * S, 0.72 * S)], card)
    polygon(draw, [(0.50 * S, 0.48 * S), (0.80 * S, 0.36 * S), (0.80 * S, 0.72 * S), (0.50 * S, 0.84 * S)], darker(card, 0.15))
    polygon(draw, [(0.32 * S, 0.31 * S), (0.62 * S, 0.43 * S), (0.68 * S, 0.41 * S), (0.38 * S, 0.29 * S)], '#E8D9B5')
    polygon(draw, [(0.62 * S, 0.43 * S), (0.68 * S, 0.41 * S), (0.68 * S, 0.53 * S), (0.62 * S, 0.55 * S)], '#E8D9B5')


def _aggregate(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.78 * S, 0.74 * S, 0.06 * S, background)
    local = chooser('aggregate', rng.random())
    tones = ('#9C978F', '#8A857E', '#B1ACA4', '#7C776F')
    for _index in range(70):
        x = local.uniform(0.18, 0.82)
        top = 0.72 - 0.34 * (1 - abs(x - 0.5) / 0.32) if abs(x - 0.5) < 0.32 else 0.72
        y = local.uniform(max(top, 0.38), 0.74)
        size = local.uniform(0.035, 0.07) * S
        ellipse(draw, box(x * S, y * S, size * 1.2, size), local.choice(tones))


def _waterproof(draw, rng, background):
    _membrane(draw, rng, background)


def _ladder(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.86 * S, 0.50 * S, 0.04 * S, background)
    colour = rng.choice(('#9AA3AD', '#E1A21B'))
    polygon(draw, [(0.36 * S, 0.84 * S), (0.44 * S, 0.14 * S), (0.48 * S, 0.14 * S), (0.40 * S, 0.84 * S)], colour)
    polygon(draw, [(0.60 * S, 0.84 * S), (0.52 * S, 0.14 * S), (0.56 * S, 0.14 * S), (0.64 * S, 0.84 * S)], colour)
    for index in range(7):
        y = 0.24 * S + index * 0.09 * S
        spread = (y - 0.14 * S) / (0.70 * S) * 0.08 * S
        rounded(draw, (0.46 * S - spread, y, 0.54 * S + spread, y + 14), 6, darker(colour, 0.2))


def _gloves(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.56 * S, 0.05 * S, background)
    colour = rng.choice(('#F2C12E', '#E07B24', '#9AA3AD'))
    rounded(draw, (0.34 * S, 0.40 * S, 0.66 * S, 0.78 * S), 50, colour)
    for index, height in enumerate((0.28, 0.22, 0.24, 0.30)):
        x = 0.35 * S + index * 0.08 * S
        rounded(draw, (x, height * S, x + 0.07 * S, 0.52 * S), 26, colour)
    rounded(draw, (0.22 * S, 0.50 * S, 0.40 * S, 0.60 * S), 26, colour)
    rounded(draw, (0.34 * S, 0.72 * S, 0.66 * S, 0.84 * S), 12, darker(colour, 0.25))


def _boots(draw, rng, background):
    S = CANVAS
    shadow(draw, S / 2, 0.82 * S, 0.66 * S, 0.05 * S, background)
    leather = rng.choice(('#8C5A33', '#3B3F44', '#A06A3B'))
    polygon(draw, [(0.30 * S, 0.24 * S), (0.52 * S, 0.24 * S), (0.54 * S, 0.56 * S), (0.80 * S, 0.62 * S), (0.82 * S, 0.76 * S), (0.24 * S, 0.76 * S), (0.26 * S, 0.40 * S)], leather)
    rounded(draw, (0.22 * S, 0.74 * S, 0.84 * S, 0.80 * S), 8, '#2B2E33')
    for index in range(4):
        y = 0.32 * S + index * 0.06 * S
        draw.line([round(0.38 * S), round(y), round(0.50 * S), round(y + 0.02 * S)], fill='#E1B12C', width=8)
    rounded(draw, (0.66 * S, 0.60 * S, 0.82 * S, 0.74 * S), 30, lighter(leather, 0.2))


def _filter(draw, rng, background):
    """A spare part: a cartridge filter with a threaded top."""
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.50 * S, 0.05 * S, background)
    body = rng.choice(('#2E6DA4', '#C0392B', '#3B4249', '#E1A21B'))
    rounded(draw, (0.32 * S, 0.30 * S, 0.68 * S, 0.82 * S), 28, body)
    rounded(draw, (0.32 * S, 0.30 * S, 0.40 * S, 0.82 * S), 20, lighter(body, 0.2))
    for y in (0.42, 0.70):
        rounded(draw, (0.32 * S, y * S, 0.68 * S, (y + 0.03) * S), 4, darker(body, 0.25))
    rounded(draw, (0.36 * S, 0.20 * S, 0.64 * S, 0.31 * S), 10, '#9AA3AD')
    for index in range(5):
        rounded(draw, (0.38 * S + index * 0.055 * S, 0.21 * S, 0.40 * S + index * 0.055 * S, 0.30 * S), 3, '#6B7178')
    ellipse(draw, box(0.50 * S, 0.20 * S, 0.12 * S, 0.05 * S), '#6B7178')


def _garden(draw, rng, background):
    """Landscaping: a young tree in a planter, with shrubs."""
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.66 * S, 0.05 * S, background)
    green = rng.choice(('#3B8E5A', '#4E9F3D', '#2E7D4F'))
    rounded(draw, (0.47 * S, 0.44 * S, 0.53 * S, 0.72 * S), 8, '#8C5A33')
    ellipse(draw, box(0.50 * S, 0.34 * S, 0.40 * S, 0.34 * S), green)
    ellipse(draw, box(0.40 * S, 0.42 * S, 0.24 * S, 0.20 * S), darker(green, 0.12))
    ellipse(draw, box(0.60 * S, 0.40 * S, 0.24 * S, 0.20 * S), lighter(green, 0.15))
    for x in (0.24, 0.76):
        ellipse(draw, box(x * S, 0.70 * S, 0.20 * S, 0.14 * S), darker(green, 0.2))
    polygon(draw, [(0.30 * S, 0.68 * S), (0.70 * S, 0.68 * S), (0.66 * S, 0.84 * S), (0.34 * S, 0.84 * S)], '#C27C4E')
    rounded(draw, (0.28 * S, 0.66 * S, 0.72 * S, 0.70 * S), 6, '#A8653D')


def _piling(draw, rng, background):
    """Piling: a rig's mast driving a pile, finished piles beside it."""
    S = CANVAS
    shadow(draw, S / 2, 0.84 * S, 0.74 * S, 0.05 * S, background)
    body = rng.choice(('#F2B41B', '#E07B24', '#C0392B'))
    rounded(draw, (0.16 * S, 0.70 * S, 0.56 * S, 0.80 * S), 0.05 * S, '#3B3F44')
    for x in (0.22, 0.31, 0.40, 0.50):
        ellipse(draw, box(x * S, 0.75 * S, 0.06 * S, 0.06 * S), '#6B7178')
    rounded(draw, (0.18 * S, 0.54 * S, 0.50 * S, 0.70 * S), 14, body)
    rounded(draw, (0.22 * S, 0.44 * S, 0.36 * S, 0.58 * S), 10, body)
    rounded(draw, (0.25 * S, 0.47 * S, 0.33 * S, 0.54 * S), 6, '#BFD9EA')
    rounded(draw, (0.52 * S, 0.12 * S, 0.58 * S, 0.80 * S), 6, darker(body, 0.1))
    draw.line([round(0.50 * S), round(0.56 * S), round(0.52 * S), round(0.30 * S)], fill=darker(body, 0.25), width=12)
    rounded(draw, (0.50 * S, 0.30 * S, 0.60 * S, 0.42 * S), 6, '#4A4F55')
    rounded(draw, (0.53 * S, 0.42 * S, 0.57 * S, 0.80 * S), 4, CONCRETE)
    for x in (0.68, 0.78):
        rounded(draw, (x * S, 0.62 * S, (x + 0.05) * S, 0.80 * S), 4, CONCRETE)
        ellipse(draw, box((x + 0.025) * S, 0.62 * S, 0.05 * S, 0.02 * S), lighter(CONCRETE, 0.3))


def _building(draw, rng, background):
    """Measured construction work: a building frame going up beside a tower crane."""
    S = CANVAS
    shadow(draw, S / 2, 0.86 * S, 0.74 * S, 0.04 * S, background)
    frame = '#B8B5AE'
    for floor in range(5):
        y = 0.80 * S - floor * 0.11 * S
        rounded(draw, (0.22 * S, y - 0.02 * S, 0.66 * S, y), 3, darker(frame, 0.15))
        if floor < 4:
            for x in (0.24, 0.39, 0.53, 0.62):
                rounded(draw, (x * S, y - 0.11 * S, (x + 0.025) * S, y - 0.02 * S), 2, frame)
    for floor in range(2):
        y = 0.80 * S - floor * 0.11 * S
        for x in (0.27, 0.42):
            rounded(draw, ((x + 0.005) * S, y - 0.095 * S, (x + 0.105) * S, y - 0.03 * S), 3, '#9FC9E3')
    crane = rng.choice(('#F2B41B', '#E07B24'))
    rounded(draw, (0.74 * S, 0.16 * S, 0.78 * S, 0.80 * S), 3, crane)
    for y in range(9):
        draw.line([round(0.74 * S), round(0.18 * S + y * 0.07 * S), round(0.78 * S), round(0.24 * S + y * 0.07 * S)], fill=darker(crane, 0.2), width=5)
    rounded(draw, (0.30 * S, 0.14 * S, 0.88 * S, 0.18 * S), 3, crane)
    rounded(draw, (0.80 * S, 0.18 * S, 0.88 * S, 0.23 * S), 3, '#6B7178')
    draw.line([round(0.42 * S), round(0.18 * S), round(0.42 * S), round(0.30 * S)], fill='#3B3F44', width=5)
    rounded(draw, (0.38 * S, 0.30 * S, 0.46 * S, 0.34 * S), 3, '#C0392B')
    rounded(draw, (0.70 * S, 0.80 * S, 0.82 * S, 0.84 * S), 3, '#4A4F55')


def _facade(draw, rng, background):
    """A façade package: a glazed curtain wall on a tower."""
    S = CANVAS
    shadow(draw, S / 2, 0.86 * S, 0.56 * S, 0.04 * S, background)
    mullion = rng.choice(('#5D6873', '#8A939B', '#3B4249'))
    polygon(draw, [(0.28 * S, 0.84 * S), (0.28 * S, 0.22 * S), (0.60 * S, 0.12 * S), (0.60 * S, 0.84 * S)], mullion)
    polygon(draw, [(0.60 * S, 0.12 * S), (0.74 * S, 0.20 * S), (0.74 * S, 0.84 * S), (0.60 * S, 0.84 * S)], darker(mullion, 0.25))
    for row in range(9):
        for col in range(4):
            x = 0.30 * S + col * 0.075 * S
            y0 = 0.26 * S + row * 0.064 * S - col * 0.022 * S
            shade = '#BFE0F0' if (row + col) % 4 else '#E8F5FB'
            polygon(draw, [(x, y0), (x + 0.065 * S, y0 - 0.019 * S), (x + 0.065 * S, y0 + 0.036 * S), (x, y0 + 0.055 * S)], shade)
    for row in range(9):
        y0 = 0.26 * S + row * 0.064 * S
        polygon(draw, [(0.61 * S, y0 - 0.06 * S), (0.73 * S, y0 - 0.0 * S), (0.73 * S, y0 + 0.045 * S), (0.61 * S, y0 - 0.015 * S)], '#8FB8CF')


MOTIFS = {
    'filter': _filter, 'garden': _garden, 'piling': _piling, 'building': _building, 'facade': _facade,
    'rebar': _rebar, 'cement': _cement, 'blocks': _blocks, 'bricks': _bricks, 'concrete': _concrete, 'beam': _beam,
    'pipe': _pipe, 'cable': _cable, 'paint': _paint, 'tiles': _tiles, 'glass': _glass, 'timber': _timber,
    'plywood': _plywood, 'sand': _sand, 'aggregate': _aggregate, 'insulation': _insulation, 'membrane': _membrane,
    'waterproof': _waterproof, 'door': _door, 'window': _window, 'light': _light, 'hvac': _hvac, 'fitting': _fitting,
    'sanitary': _sanitary, 'safety': _safety, 'vest': _vest, 'gloves': _gloves, 'boots': _boots, 'tools': _tools,
    'fuel': _fuel, 'panel': _panel, 'scaffold': _scaffold, 'barrier': _barrier, 'fence': _fence, 'ladder': _ladder,
    'excavator': _excavator, 'crane': _crane, 'generator': _generator, 'mixer': _mixer, 'service': _service,
    'drawing': _drawing, 'document': _document, 'subcontract': _subcontract, 'truck': _truck, 'meal': _meal,
    'travel': _travel, 'phone': _phone, 'gift': _gift, 'car': _car, 'money': _money, 'clock': _clock,
    'furniture': _furniture, 'laptop': _laptop, 'box': _box,
}

# ------------------------------------------------------------------ fictional company logos

BRANDS = ('#1F5F7A', '#2E6B4F', '#8A3B2E', '#5B4B8A', '#B5762A', '#3B5A80', '#7A2E4F', '#4E6B2E', '#2F4858', '#A0522D',
          '#006D77', '#6D597A')
LOGO_BACKGROUNDS = ('#FFFFFF', '#F7F5F0', '#F2F5F7')


def logo(seed, *, mark=None):
    """A simple geometric mark for a fictional company: no letters, no real company's sign. ``mark`` picks the shape
    (a key of MARKS); otherwise the seed chooses one."""
    rng = chooser('logo', seed, mark)
    if mark not in MARKS:
        mark = rng.choice(sorted(MARKS))
    image, draw = canvas(rng.choice(LOGO_BACKGROUNDS))
    first = rng.choice(BRANDS)
    second = rng.choice([colour for colour in BRANDS if colour != first])
    MARKS[mark](draw, first, second, rng)
    return finish(image)


def _mark_tower(draw, first, second, rng):
    S = CANVAS
    for index, (x, height) in enumerate(((0.24, 0.36), (0.40, 0.56), (0.56, 0.46), (0.72, 0.30))):
        colour = first if index % 2 == 0 else second
        rounded(draw, (x * S, (0.80 - height) * S, (x + 0.13) * S, 0.80 * S), 10, colour)
        for row in range(int(height / 0.09)):
            rounded(draw, ((x + 0.035) * S, (0.80 - height + 0.05 + row * 0.09) * S, (x + 0.095) * S, (0.80 - height + 0.08 + row * 0.09) * S), 4, lighter(colour, 0.5))


def _mark_peaks(draw, first, second, rng):
    S = CANVAS
    polygon(draw, [(0.14 * S, 0.76 * S), (0.42 * S, 0.26 * S), (0.70 * S, 0.76 * S)], first)
    polygon(draw, [(0.42 * S, 0.76 * S), (0.64 * S, 0.40 * S), (0.86 * S, 0.76 * S)], second)
    polygon(draw, [(0.42 * S, 0.26 * S), (0.50 * S, 0.40 * S), (0.34 * S, 0.40 * S)], lighter(first, 0.6))


def _mark_arch(draw, first, second, rng):
    S = CANVAS
    draw.arc([round(v) for v in (0.16 * S, 0.22 * S, 0.84 * S, 0.98 * S)], 180, 360, fill=first, width=round(0.09 * S))
    for x in (0.26, 0.38, 0.50, 0.62, 0.74):
        rounded(draw, (x * S - 10, 0.44 * S, x * S + 10, 0.70 * S), 6, second)
    rounded(draw, (0.12 * S, 0.68 * S, 0.88 * S, 0.76 * S), 8, first)


def _mark_wave(draw, first, second, rng):
    S = CANVAS
    for band, colour in enumerate((first, second, lighter(first, 0.35))):
        points = []
        for step in range(41):
            x = 0.14 + 0.72 * step / 40
            y = 0.40 + band * 0.13 + 0.05 * math.sin(step / 40 * math.pi * 2 + band)
            points.append((x * S, y * S))
        draw.line([(round(x), round(y)) for x, y in points], fill=colour, width=round(0.07 * S), joint='curve')


def _mark_hexagon(draw, first, second, rng):
    S = CANVAS

    def hexagon(radius):
        return [(0.50 * S + radius * math.cos(math.radians(60 * k + 30)), 0.50 * S + radius * math.sin(math.radians(60 * k + 30))) for k in range(6)]
    polygon(draw, hexagon(0.36 * S), first)
    polygon(draw, hexagon(0.24 * S), lighter(first, 0.85))
    polygon(draw, hexagon(0.15 * S), second)


def _mark_grid(draw, first, second, rng):
    S = CANVAS
    accent = rng.randrange(4)
    for index in range(4):
        x = 0.22 + (index % 2) * 0.30
        y = 0.22 + (index // 2) * 0.30
        rounded(draw, (x * S, y * S, (x + 0.26) * S, (y + 0.26) * S), 30, second if index == accent else first)


def _mark_sun(draw, first, second, rng):
    S = CANVAS
    for ray in range(12):
        angle = math.radians(ray * 30)
        draw.line([round(0.50 * S + 0.22 * S * math.cos(angle)), round(0.50 * S + 0.22 * S * math.sin(angle)),
                   round(0.50 * S + 0.36 * S * math.cos(angle)), round(0.50 * S + 0.36 * S * math.sin(angle))], fill=second, width=round(0.045 * S))
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.36 * S, 0.36 * S), first)


def leaf_points(start, end, width, steps=24):
    """A leaf (pointed at both ends) from ``start`` to ``end``, ``width`` across at its widest."""
    (x0, y0), (x1, y1) = start, end
    length = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    nx, ny = -uy, ux
    upper, lower = [], []
    for step in range(steps + 1):
        s = step / steps
        half = width / 2 * math.sin(math.pi * s) ** 0.8
        px, py = x0 + ux * length * s, y0 + uy * length * s
        upper.append((px + nx * half, py + ny * half))
        lower.append((px - nx * half, py - ny * half))
    return upper + lower[::-1]


def _mark_leaf(draw, first, second, rng):
    S = CANVAS
    polygon(draw, leaf_points((0.24 * S, 0.80 * S), (0.80 * S, 0.22 * S), 0.40 * S), first)
    polygon(draw, leaf_points((0.22 * S, 0.80 * S), (0.42 * S, 0.40 * S), 0.18 * S), second)
    draw.line([round(0.26 * S), round(0.76 * S), round(0.74 * S), round(0.28 * S)], fill=lighter(first, 0.6), width=14)


def _mark_bolt(draw, first, second, rng):
    S = CANVAS
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.72 * S, 0.72 * S), first)
    polygon(draw, [(0.56 * S, 0.18 * S), (0.32 * S, 0.54 * S), (0.48 * S, 0.54 * S), (0.42 * S, 0.84 * S), (0.68 * S, 0.44 * S), (0.52 * S, 0.44 * S)], '#F2C12E')


def _mark_drop(draw, first, second, rng):
    S = CANVAS
    ellipse(draw, box(0.50 * S, 0.60 * S, 0.44 * S, 0.44 * S), first)
    polygon(draw, [(0.50 * S, 0.14 * S), (0.30 * S, 0.52 * S), (0.70 * S, 0.52 * S)], first)
    ellipse(draw, box(0.42 * S, 0.62 * S, 0.10 * S, 0.14 * S), lighter(first, 0.6))
    rounded(draw, (0.24 * S, 0.84 * S, 0.76 * S, 0.88 * S), 8, second)


def _mark_beam(draw, first, second, rng):
    S = CANVAS
    rounded(draw, (0.22 * S, 0.22 * S, 0.78 * S, 0.34 * S), 10, first)
    rounded(draw, (0.43 * S, 0.30 * S, 0.57 * S, 0.70 * S), 6, first)
    rounded(draw, (0.22 * S, 0.66 * S, 0.78 * S, 0.78 * S), 10, first)
    rounded(draw, (0.14 * S, 0.84 * S, 0.86 * S, 0.88 * S), 8, second)


def _mark_brick(draw, first, second, rng):
    S = CANVAS
    for row in range(4):
        offset = 0 if row % 2 == 0 else 0.10
        for col in range(3 if row % 2 == 0 else 2):
            x = 0.20 + offset + col * 0.20
            y = 0.24 + row * 0.14
            rounded(draw, (x * S, y * S, (x + 0.18) * S, (y + 0.11) * S), 8, second if (row + col) % 4 == 1 else first)


def _mark_gear(draw, first, second, rng):
    S = CANVAS
    for tooth in range(8):
        angle = math.radians(tooth * 45)
        ellipse(draw, box(0.50 * S + 0.30 * S * math.cos(angle), 0.50 * S + 0.30 * S * math.sin(angle), 0.14 * S, 0.14 * S), first)
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.60 * S, 0.60 * S), first)
    ellipse(draw, box(0.50 * S, 0.50 * S, 0.26 * S, 0.26 * S), second)


def _mark_shield(draw, first, second, rng):
    S = CANVAS
    polygon(draw, [(0.24 * S, 0.20 * S), (0.76 * S, 0.20 * S), (0.76 * S, 0.50 * S), (0.50 * S, 0.84 * S), (0.24 * S, 0.50 * S)], first)
    polygon(draw, [(0.50 * S, 0.20 * S), (0.76 * S, 0.20 * S), (0.76 * S, 0.50 * S), (0.50 * S, 0.84 * S)], darker(first, 0.15))
    draw.line([round(0.36 * S), round(0.50 * S), round(0.46 * S), round(0.60 * S), round(0.66 * S), round(0.38 * S)], fill=second, width=round(0.05 * S))


def _mark_house(draw, first, second, rng):
    S = CANVAS
    polygon(draw, [(0.14 * S, 0.50 * S), (0.50 * S, 0.18 * S), (0.86 * S, 0.50 * S)], first)
    rounded(draw, (0.24 * S, 0.48 * S, 0.76 * S, 0.82 * S), 8, second)
    rounded(draw, (0.44 * S, 0.60 * S, 0.56 * S, 0.82 * S), 6, lighter(second, 0.7))


def _mark_columns(draw, first, second, rng):
    S = CANVAS
    polygon(draw, [(0.16 * S, 0.34 * S), (0.50 * S, 0.16 * S), (0.84 * S, 0.34 * S)], first)
    for x in (0.24, 0.40, 0.56, 0.72):
        rounded(draw, (x * S, 0.38 * S, (x + 0.06) * S, 0.72 * S), 6, second)
    rounded(draw, (0.16 * S, 0.74 * S, 0.84 * S, 0.82 * S), 8, first)


def _mark_compass(draw, first, second, rng):
    S = CANVAS
    polygon(draw, [(0.18 * S, 0.80 * S), (0.82 * S, 0.80 * S), (0.18 * S, 0.24 * S)], first)
    polygon(draw, [(0.30 * S, 0.70 * S), (0.56 * S, 0.70 * S), (0.30 * S, 0.47 * S)], lighter(first, 0.85))
    ellipse(draw, box(0.66 * S, 0.34 * S, 0.20 * S, 0.20 * S), second)


def _mark_road(draw, first, second, rng):
    S = CANVAS
    polygon(draw, [(0.40 * S, 0.18 * S), (0.60 * S, 0.18 * S), (0.86 * S, 0.84 * S), (0.14 * S, 0.84 * S)], first)
    for index in range(4):
        y = 0.26 + index * 0.15
        width = 0.02 + index * 0.012
        polygon(draw, [((0.50 - width) * S, y * S), ((0.50 + width) * S, y * S), ((0.50 + width * 1.2) * S, (y + 0.08) * S), ((0.50 - width * 1.2) * S, (y + 0.08) * S)], second)


MARKS = {'tower': _mark_tower, 'peaks': _mark_peaks, 'arch': _mark_arch, 'wave': _mark_wave, 'hexagon': _mark_hexagon,
         'grid': _mark_grid, 'sun': _mark_sun, 'leaf': _mark_leaf, 'bolt': _mark_bolt, 'drop': _mark_drop, 'beam': _mark_beam,
         'brick': _mark_brick, 'gear': _mark_gear, 'shield': _mark_shield, 'house': _mark_house, 'columns': _mark_columns,
         'compass': _mark_compass, 'road': _mark_road}

# ------------------------------------------------------------------ vehicles


def vehicle(kind, seed=''):
    """The type of vehicle on a round badge: 'pickup', 'bus', 'tanker', 'truck', 'van', 'car' or 'plant'."""
    rng = chooser('vehicle', kind, seed)
    background = rng.choice(PRODUCT_BACKGROUNDS)
    image, draw = canvas(background)
    ring = rng.choice(BRANDS)
    ellipse(draw, box(CANVAS / 2, CANVAS / 2, CANVAS * 0.90, CANVAS * 0.90), ring)
    ellipse(draw, box(CANVAS / 2, CANVAS / 2, CANVAS * 0.80, CANVAS * 0.80), lighter(background, 0.55))
    paint = rng.choice(('#2E6DA4', '#C0392B', '#2E7D4F', '#E1A21B', '#5D6873'))
    VEHICLES.get(kind, _vehicle_car)(draw, paint, rng)
    return finish(image)


def _vehicle_pickup(draw, paint, rng):
    S = CANVAS
    ground = 0.66
    rounded(draw, (0.16 * S, (ground - 0.15) * S, 0.84 * S, (ground - 0.03) * S), 24, paint)
    polygon(draw, [(0.42 * S, (ground - 0.15) * S), (0.48 * S, (ground - 0.30) * S), (0.70 * S, (ground - 0.30) * S), (0.78 * S, (ground - 0.15) * S)], paint)
    polygon(draw, [(0.47 * S, (ground - 0.155) * S), (0.51 * S, (ground - 0.27) * S), (0.58 * S, (ground - 0.27) * S), (0.58 * S, (ground - 0.155) * S)], '#BFD9EA')
    polygon(draw, [(0.61 * S, (ground - 0.155) * S), (0.61 * S, (ground - 0.27) * S), (0.69 * S, (ground - 0.27) * S), (0.75 * S, (ground - 0.155) * S)], '#BFD9EA')
    rounded(draw, (0.16 * S, (ground - 0.19) * S, 0.42 * S, (ground - 0.15) * S), 6, darker(paint, 0.2))
    rounded(draw, (0.78 * S, (ground - 0.12) * S, 0.84 * S, (ground - 0.08) * S), 6, '#F7E28A')
    for x in (0.28, 0.72):
        ellipse(draw, box(x * S, ground * S - 6, 0.14 * S, 0.14 * S), '#2B2E33')
        ellipse(draw, box(x * S, ground * S - 6, 0.06 * S, 0.06 * S), '#9AA1A8')


def _vehicle_bus(draw, paint, rng):
    S = CANVAS
    ground = 0.68
    rounded(draw, (0.12 * S, (ground - 0.34) * S, 0.88 * S, (ground - 0.03) * S), 30, paint)
    for index in range(6):
        x = 0.16 + index * 0.11
        rounded(draw, (x * S, (ground - 0.30) * S, (x + 0.09) * S, (ground - 0.18) * S), 8, '#BFD9EA')
    rounded(draw, (0.12 * S, (ground - 0.13) * S, 0.88 * S, (ground - 0.10) * S), 4, darker(paint, 0.2))
    rounded(draw, (0.83 * S, (ground - 0.08) * S, 0.88 * S, (ground - 0.05) * S), 4, '#F7E28A')
    for x in (0.26, 0.72):
        ellipse(draw, box(x * S, ground * S - 6, 0.13 * S, 0.13 * S), '#2B2E33')
        ellipse(draw, box(x * S, ground * S - 6, 0.06 * S, 0.06 * S), '#9AA1A8')


def _vehicle_tanker(draw, paint, rng):
    S = CANVAS
    ground = 0.68
    rounded(draw, (0.12 * S, (ground - 0.30) * S, 0.64 * S, (ground - 0.08) * S), 0.11 * S, '#DDE3E8')
    rounded(draw, (0.12 * S, (ground - 0.30) * S, 0.64 * S, (ground - 0.25) * S), 12, '#EEF2F5')
    for x in (0.26, 0.38, 0.50):
        rounded(draw, (x * S - 4, (ground - 0.30) * S, x * S + 4, (ground - 0.08) * S), 2, '#AEB6BE')
    rounded(draw, (0.30 * S, (ground - 0.18) * S, 0.46 * S, (ground - 0.15) * S), 4, '#3F7FB8')
    _truck_body(draw, paint, ground, load=False)


def _vehicle_truck(draw, paint, rng):
    _truck_body(draw, paint, 0.68)


def _vehicle_van(draw, paint, rng):
    S = CANVAS
    ground = 0.68
    rounded(draw, (0.14 * S, (ground - 0.34) * S, 0.86 * S, (ground - 0.03) * S), 34, paint)
    polygon(draw, [(0.66 * S, (ground - 0.31) * S), (0.78 * S, (ground - 0.31) * S), (0.84 * S, (ground - 0.18) * S), (0.66 * S, (ground - 0.18) * S)], '#BFD9EA')
    rounded(draw, (0.20 * S, (ground - 0.30) * S, 0.40 * S, (ground - 0.18) * S), 8, '#BFD9EA')
    rounded(draw, (0.46 * S, (ground - 0.30) * S, 0.62 * S, (ground - 0.08) * S), 6, None, darker(paint, 0.2), 6)
    for x in (0.28, 0.72):
        ellipse(draw, box(x * S, ground * S - 6, 0.13 * S, 0.13 * S), '#2B2E33')
        ellipse(draw, box(x * S, ground * S - 6, 0.06 * S, 0.06 * S), '#9AA1A8')


def _vehicle_car(draw, paint, rng):
    _car_body(draw, paint, 0.66)


def _vehicle_plant(draw, paint, rng):
    _excavator(draw, rng, '#FFFFFF')


VEHICLES = {'pickup': _vehicle_pickup, 'bus': _vehicle_bus, 'tanker': _vehicle_tanker, 'truck': _vehicle_truck,
            'van': _vehicle_van, 'car': _vehicle_car, 'plant': _vehicle_plant}


def make_icon(size=SIZE):
    """One neutral badge for every car make the engine ships (owner, 19 November 2026: no car makers' trademarks, in
    every database; the make and model stay as text): a plain grey car, the same for all of them. The product ships
    it at 128 px as jakh_resources/static/img/neutral_make.png (python -c "import demo_r45_drawing as d;
    open(path, 'wb').write(d.make_icon(128))" from scripts/)."""
    image, draw = canvas('#EEF1F3')
    ellipse(draw, box(CANVAS / 2, CANVAS / 2, CANVAS * 0.90, CANVAS * 0.90), '#8A939B')
    ellipse(draw, box(CANVAS / 2, CANVAS / 2, CANVAS * 0.80, CANVAS * 0.80), '#F7F8F9')
    _car_body(draw, '#6B7884', 0.66)
    return finish(image, size)

# ------------------------------------------------------------------ backdrops

SCENE = (1280, 720)


def scene(seed=''):
    """A wide backdrop of a site at the edge of the city (glazed towers, a tower crane, the desert ridge), for a
    survey's background: 1280 x 720 PNG, no text."""
    rng = chooser('scene', seed)
    width, height = SCENE[0] * SCALE, SCENE[1] * SCALE
    sky_top, sky_bottom = rng.choice((('#9CC9E8', '#E8F2F8'), ('#A9C8E3', '#F3EBDD'), ('#8FBFE0', '#EAF3F6')))
    image = Image.new('RGB', (width, height), sky_bottom)
    draw = ImageDraw.Draw(image)
    bands = 12
    for band in range(bands):
        draw.rectangle([0, round(band * height * 0.62 / bands), width, round((band + 1) * height * 0.62 / bands)],
                       fill=mix(sky_top, sky_bottom, band / (bands - 1)))
    ellipse(draw, box(width * 0.82, height * 0.20, height * 0.16, height * 0.16), '#FFF3C4')
    ridge = [(0, height * 0.70)] + [(width * step / 8, height * (0.62 + 0.04 * math.sin(step * 1.7 + rng.random()))) for step in range(9)] + [(width, height * 0.70)]
    polygon(draw, ridge + [(width, height), (0, height)], '#E3CDA4')
    local = chooser('scene-towers', seed)
    x = width * 0.04
    while x < width * 0.92:
        tower_width = local.uniform(0.05, 0.09) * width
        tower_height = local.uniform(0.22, 0.48) * height
        base = height * 0.74
        glass = local.choice(('#6E9DBB', '#7FA9C4', '#5D8CAB', '#8DB4CB'))
        rounded(draw, (x, base - tower_height, x + tower_width, base), 6, glass)
        for row in range(int(tower_height / (height * 0.035))):
            y = base - tower_height + 14 + row * height * 0.035
            draw.line([round(x + 8), round(y), round(x + tower_width - 8), round(y)], fill=lighter(glass, 0.25), width=4)
        x += tower_width + local.uniform(0.01, 0.04) * width
    crane = '#E9A21B'
    cx = width * 0.70
    rounded(draw, (cx, height * 0.18, cx + 26, height * 0.74), 4, crane)
    for row in range(14):
        y = height * 0.20 + row * height * 0.039
        draw.line([round(cx), round(y), round(cx + 26), round(y + height * 0.03)], fill=darker(crane, 0.2), width=5)
    rounded(draw, (cx - width * 0.20, height * 0.17, cx + width * 0.07, height * 0.19), 4, crane)
    draw.line([round(cx - width * 0.12), round(height * 0.19), round(cx - width * 0.12), round(height * 0.40)], fill='#3B3F44', width=5)
    rounded(draw, (cx - width * 0.13, height * 0.40, cx - width * 0.11, height * 0.43), 3, '#C0392B')
    polygon(draw, [(0, height * 0.74), (width, height * 0.74), (width, height), (0, height)], '#D9C08E')
    rounded(draw, (0, height * 0.86, width, height * 0.90), 0, '#C9AE7B')
    small = image.resize(SCENE, Image.Resampling.LANCZOS)
    flat = small.quantize(colors=COLOURS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    out = io.BytesIO()
    flat.save(out, 'PNG', optimize=True)
    return out.getvalue()
