#!/usr/bin/env python3
"""Guarded R26 website release for P6 suggestion ranking."""
from website_release_r23 import configure

PARENT_IMAGE = 'sha256:fe6863ea75fca98fb94a7a5b23fcab068b083730f6a726f1325088c6a6680cc3'


if __name__ == '__main__':
    configure(26, PARENT_IMAGE).main()
