#!/usr/bin/env python3
"""Guarded R27 website release for procurement and certificate suggestion ranking."""
from website_release_r23 import configure

PARENT_IMAGE = 'sha256:5e75b2c940c5b1a3884ba403154ebb8c6351fbab71b0963bbe7180a81d2566ac'


if __name__ == '__main__':
    configure(27, PARENT_IMAGE).main()
