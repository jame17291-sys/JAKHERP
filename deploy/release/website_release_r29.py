#!/usr/bin/env python3
"""Guarded R29 website release for bilingual ERP query variants and typo handling."""
from website_release_r23 import configure

PARENT_IMAGE = 'sha256:bd7a89435c73d19532783b3aa5c31170ef88f3be8657e2269daee836eaa7258e'


if __name__ == '__main__':
    configure(29, PARENT_IMAGE).main()
