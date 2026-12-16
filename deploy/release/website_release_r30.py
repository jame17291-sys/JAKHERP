#!/usr/bin/env python3
"""Guarded R30 website release for direct bilingual ERP workflow guides."""
from website_release_r23 import configure

PARENT_IMAGE = 'sha256:0a5377fc60a39de4f868746aa27488e514cc5e5b6a6d5e16de334b6726008361'


if __name__ == '__main__':
    configure(30, PARENT_IMAGE).main()
