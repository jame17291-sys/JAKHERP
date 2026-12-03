#!/usr/bin/env python3
"""Guarded R24 website release. Bound the chatbot to approved commercial terms."""
from website_release_r23 import configure

PARENT_IMAGE = 'sha256:eb7d62053d7f82eafdc6fead667195a7a1d5beb97fc8f6bdcb3c1b48d679f53d'


if __name__ == '__main__':
    configure(24, PARENT_IMAGE).main()
