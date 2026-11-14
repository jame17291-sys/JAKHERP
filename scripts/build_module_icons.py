"""Render each JAKH addon's module icon from the native Material Symbols font.

Odoo shows an addon's ``static/description/icon.png`` beside its records in the
activity menu, inbox notifications and the Apps list; without one it falls back to
the generic base cube. These icons reuse the home screen's glyphs and soft teal
tile (see ``jakh_core/static/src/home.scss``). Like Odoo's own icon-to-PNG route
(``mail/controllers/mail.py``), this renders by codepoint from the native backend
font with Pillow, which has no ligature shaper.

    python -B scripts/build_module_icons.py --source <unpacked native source>
"""
import argparse
import ast
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
# One glyph per addon: its home-screen area icon where it has one.
MODULE_ICONS = {
    'jakh_ai': 'wand_stars',            # the AI review button
    'jakh_assurance': 'checklist',      # Site, Quality & HSE
    'jakh_branding': 'palette',
    'jakh_core': 'home',                # My Work
    'jakh_designer': 'design_services',  # Studio
    'jakh_estimate': 'calculate',       # Tender & Estimating
    'jakh_mcp': 'link',                 # AI connections
    'jakh_meeting': 'videocam',
    'jakh_migration': 'database',
    'jakh_operations': 'contract',      # Commercial
    'jakh_portal': 'forum',             # Contract administration
    'jakh_resources': 'badge',          # People & HR
    'jakh_workflow': 'rocket_launch',   # Project onboarding
}
SIZE = 256
SCALE = 4  # Supersample the tile so its rounded corners are anti-aliased.
RADIUS = 70  # 12px on the home screen's 44px tile.
GLYPH = 140  # 24px on the home screen's 44px tile.
TILE = (0xED, 0xF5, 0xF1, 255)
INK = (0x43, 0x8A, 0x75, 255)
FONT = 'odoo/addons/web/static/src/libs/materialsymbols/material_symbols_backend.woff'
CODEPOINTS = 'odoo/addons/web/icons.py'


def codepoints(source):
    """Read glyph codepoints from the generated native table without importing Odoo."""
    tree = ast.parse((source / CODEPOINTS).read_text())
    table = next(node.value.args[0] for node in tree.body if isinstance(node, ast.Assign)
                 and any(getattr(target, 'id', None) == 'ICONS' for target in node.targets))
    result = {}
    for key, value in zip(table.keys, table.values):
        for k, v in zip(value.keys, value.values):
            if k.value == 'codepoint':
                result[key.value] = v.value
    return result


def render(font, codepoint):
    big = SIZE * SCALE
    tile = Image.new('RGBA', (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(tile).rounded_rectangle((0, 0, big - 1, big - 1), RADIUS * SCALE, fill=TILE)
    image = tile.resize((SIZE, SIZE), Image.LANCZOS)
    draw = ImageDraw.Draw(image)
    glyph = chr(codepoint)
    left, top, right, bottom = draw.textbbox((0, 0), glyph, font=font)
    position = ((SIZE - (right - left)) / 2 - left, (SIZE - (bottom - top)) / 2 - top)
    draw.text(position, glyph, font=font, fill=INK)
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='Unpacked native source root')
    args = parser.parse_args()
    points = codepoints(args.source)
    font = ImageFont.truetype(str(args.source / FONT), GLYPH)
    addons = sorted(p.name for p in (ROOT / 'addons').iterdir() if (p / '__manifest__.py').is_file())
    if sorted(MODULE_ICONS) != addons:
        raise SystemExit('Every JAKH addon needs exactly one module icon glyph')
    for module, name in MODULE_ICONS.items():
        target = ROOT / 'addons' / module / 'static/description/icon.png'
        target.parent.mkdir(parents=True, exist_ok=True)
        render(font, points[name]).save(target, optimize=True)
        print(module, name, target.relative_to(ROOT))


if __name__ == '__main__':
    main()
