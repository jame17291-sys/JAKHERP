#!/usr/bin/env python3
"""Guarded R28 website release for the bilingual ERP workflow search audit."""
from website_release_r23 import configure

PARENT_IMAGE = 'sha256:2e37386cda948769c893aecaa6037fb13276f2472dd56a28359b77dc081d4536'


if __name__ == '__main__':
    configure(28, PARENT_IMAGE).main()
