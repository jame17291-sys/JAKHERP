#!/usr/bin/env python3
"""Encode demo captures (website R15) as WebP at 2x and 1x for srcset.

Usage: ../.venv/bin/python -B scripts/encode-screens.py <capture folder> <date stamp>
Reads <name>-en.png / <name>-ar.png (2560x1600 from capture-demo-screens.mjs) and writes
public/assets/product-<name>[-ar]-<stamp>-2560.webp and -1280.webp (quality 85, method 6).
"""
import sys
from pathlib import Path

from PIL import Image

ASSETS = Path(__file__).resolve().parents[1] / 'public' / 'assets'


def main(folder, stamp):
    for source in sorted(Path(folder).glob('*-[ea][nr].png')):
        name, lang = source.stem.rsplit('-', 1)
        image = Image.open(source).convert('RGB')
        if image.width != 2560:
            raise SystemExit(f'{source.name}: expected a 2560 px wide 2x capture, got {image.size}')
        suffix = '-ar' if lang == 'ar' else ''
        for width in (2560, 1280):
            resized = image if width == image.width else image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
            target = ASSETS / f'product-{name}{suffix}-{stamp}-{width}.webp'
            resized.save(target, 'WEBP', quality=85, method=6)
            print(f'{target.name}\t{resized.width}x{resized.height}\t{target.stat().st_size // 1024} KB')


if __name__ == '__main__':
    main(*sys.argv[1:3])
