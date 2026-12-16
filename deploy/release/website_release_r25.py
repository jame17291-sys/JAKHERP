#!/usr/bin/env python3
"""Guarded R25 website release for the bilingual workflow assistant."""
from website_release_r23 import configure

PARENT_IMAGE = 'sha256:4061da79655fa56150d9053ca4bb9e6c697ec32c2e3a25c2067a297fa23d498c'


if __name__ == '__main__':
    configure(25, PARENT_IMAGE).main()
