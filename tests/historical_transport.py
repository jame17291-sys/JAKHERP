"""Frozen accepted source bytes used only to validate superseded transport recipes.

Old commands must run from their pinned commits, never today's addon checkout.
R30's candidate tests compare the new delta and versions to current source bytes.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def source_bytes(path, *, release='r28'):
    if release == 'r28' and path == 'addons/jakh_resources/__manifest__.py':
        return (ROOT / 'tests/fixtures/r28/resources-manifest.py').read_bytes()
    if path in ('addons/jakh_mcp/__manifest__.py', 'addons/jakh_mcp/models/tools.py'):
        return (ROOT / 'tests/fixtures/r28' / path).read_bytes()
    frozen_path = 'handbook.json' if path == 'addons/jakh_core/data/documentation/handbook.json' else path
    frozen = ROOT / 'tests/fixtures/r29' / frozen_path
    if frozen.is_file():
        return frozen.read_bytes()
    return (ROOT / path).read_bytes()
