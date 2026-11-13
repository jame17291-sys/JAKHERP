"""Frozen R28 bytes used only to validate superseded transport recipes.

Old commands must run from their pinned commits, never today's addon checkout.
R29's transport tests continue to compare every input to current source bytes.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def source_bytes(path):
    if path == 'addons/jakh_resources/__manifest__.py':
        return (ROOT / 'tests/fixtures/r28/resources-manifest.py').read_bytes()
    return (ROOT / path).read_bytes()
